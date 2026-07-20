import asyncio
from functools import partial

import chess.engine

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.api.auth import get_current_user_id
from app.db.repository import save_game
from app.models.schemas import AnalysisResponse, PlayerColor
from app.services.stockfish_analyzer import analyze_pgn_file

router = APIRouter()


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

    content = await file.read()
    if not content.strip():
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    try:
        # Stockfish is CPU-heavy — run off the event loop so other requests stay responsive.
        loop = asyncio.get_running_loop()
        summary, issues, highlights, tactical_events = await loop.run_in_executor(
            None,
            partial(analyze_pgn_file, content, player_color.value),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except chess.engine.EngineError as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Could not start Stockfish. Check STOCKFISH_PATH in backend/.env "
                f"and ensure Stockfish is installed. ({exc})"
            ),
        ) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=500,
            detail="Stockfish binary not found. Set STOCKFISH_PATH in backend/.env.",
        ) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc

    response = AnalysisResponse(
        summary=summary,
        issues=issues,
        highlights=highlights,
        tactical_events=tactical_events,
        coaching_notes=None,
    )

    save_game(
        user_id=user_id,
        pgn_text=content.decode("utf-8", errors="replace"),
        player_color=player_color,
        analysis=response,
    )

    return response
