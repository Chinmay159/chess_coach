import asyncio
import logging
from contextvars import copy_context
from functools import partial

import chess.engine

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.api.auth import get_current_user_id
from app.db.repository import StoredGame, save_game, save_game_behavior_signals
from app.models.schemas import AnalysisResponse, PlayerColor
from app.services.behavior_scanner import behavior_signals_to_json, scan_game
from app.services.perf import perf_context, perf_span
from app.services.stockfish_analyzer import analyze_pgn_file

router = APIRouter()
logger = logging.getLogger(__name__)

MAX_PGN_UPLOAD_BYTES = 2 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024


async def _read_pgn_with_limit(file: UploadFile) -> bytes:
    chunks: list[bytes] = []
    total = 0

    while True:
        chunk = await file.read(UPLOAD_CHUNK_BYTES)
        if not chunk:
            break

        total += len(chunk)
        if total > MAX_PGN_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="PGN file is too large. Upload a single-game PGN under 2 MB.",
            )
        chunks.append(chunk)

    return b"".join(chunks)


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_pgn(
    file: UploadFile = File(...),
    player_color: PlayerColor = Form(...),
    user_id: str = Depends(get_current_user_id),
) -> AnalysisResponse:
    """
    Accept a PGN upload, run Stockfish on every move, return classified issues.
    """
    if not file.filename or not file.filename.lower().endswith(".pgn"):
        raise HTTPException(status_code=400, detail="Please upload a .pgn file.")

    with perf_context("analyze"):
        with perf_span("analysis.read_upload", filename=file.filename):
            content = await _read_pgn_with_limit(file)
        if not content.strip():
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")

        try:
            # Stockfish is CPU-heavy — run off the event loop so other requests stay responsive.
            loop = asyncio.get_running_loop()
            context = copy_context()
            with perf_span(
                "analysis.engine_total",
                player_color=player_color.value,
                upload_bytes=len(content),
            ):
                summary, issues, highlights, tactical_events = await loop.run_in_executor(
                    None,
                    partial(context.run, analyze_pgn_file, content, player_color.value),
                )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except chess.engine.EngineError as exc:
            logger.exception("Stockfish engine failed during analysis")
            raise HTTPException(
                status_code=500,
                detail="The analysis engine could not start. Please contact support if this continues.",
            ) from exc
        except FileNotFoundError as exc:
            logger.exception("Stockfish binary was not found during analysis")
            raise HTTPException(
                status_code=500,
                detail="The analysis engine is not configured correctly. Please contact support.",
            ) from exc
        except Exception as exc:
            logger.exception("Analysis failed")
            raise HTTPException(
                status_code=500,
                detail="Analysis failed. Please try again later.",
            ) from exc

        analysis_response = AnalysisResponse(
            summary=summary,
            issues=issues,
            highlights=highlights,
            tactical_events=tactical_events,
            coaching_notes=None,
        )

        with perf_span("analysis.persist_game", issues=len(issues), highlights=len(highlights)):
            saved = save_game(
                user_id=user_id,
                pgn_text=content.decode("utf-8", errors="replace"),
                player_color=player_color,
                analysis=analysis_response,
            )
        with perf_span("analysis.behavior_scan_game", game_id=saved.id):
            behavior_signals = scan_game(
                StoredGame(
                    id=saved.id,
                    public_id=saved.public_id,
                    user_id=user_id.strip(),
                    pgn_text=content.decode("utf-8", errors="replace"),
                    player_color=player_color.value,
                    summary=summary,
                    issues=issues,
                    highlights=highlights,
                    tactical_events=tactical_events,
                    behavior_signals=None,
                    created_at="",
                )
            )
        with perf_span("analysis.persist_behavior_signals", game_id=saved.id):
            save_game_behavior_signals(
                saved.id,
                user_id,
                behavior_signals_to_json(behavior_signals),
            )

        return AnalysisResponse(
            summary=summary,
            issues=issues,
            highlights=highlights,
            tactical_events=tactical_events,
            stored_game_id=saved.id,
            stored_game_public_id=saved.public_id,
            coaching_notes=None,
        )
