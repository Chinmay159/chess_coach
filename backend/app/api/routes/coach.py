from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Iterator

from fastapi import APIRouter, Depends
from fastapi.concurrency import iterate_in_threadpool
from fastapi.responses import StreamingResponse

from app.api.auth import get_current_user_id
from app.db.behavior_cache import games_fingerprint, get_cached_behavior, save_behavior_cache
from app.db.repository import list_games_for_user, save_game_behavior_signals
from app.models.coach_schemas import CoachChatRequest, CoachChatResponse
from app.services.behavior_analyzer import build_behavior_model_from_signals
from app.services.behavior_scanner import (
    behavior_signals_from_json,
    behavior_signals_to_json,
    scan_game,
)
from app.services.coach_context import CoachContextBuilder
from app.services.gemini_coach import generate_coach_reply, stream_coach_reply
from app.services.perf import perf_context, perf_event, perf_span
from app.services.profile_aggregator import build_player_profile

router = APIRouter(prefix="/coach", tags=["coach"])
logger = logging.getLogger(__name__)


async def _build_context(request: CoachChatRequest, user_id: str):
    with perf_span("coach.list_games"):
        games = await asyncio.to_thread(list_games_for_user, user_id)
    with perf_span("coach.build_player_profile", games=len(games)):
        profile = await asyncio.to_thread(build_player_profile, games)

    with perf_span("coach.behavior_fingerprint", games=len(games)):
        fingerprint = games_fingerprint(games)
    with perf_span("coach.behavior_cache_lookup"):
        behavior = await asyncio.to_thread(get_cached_behavior, user_id, fingerprint)
    perf_event("coach.behavior_cache_result", hit=behavior is not None)
    if behavior is None:
        game_signals = []
        reprocessed_games = 0
        with perf_span("coach.load_game_signals", games=len(games)):
            for game in games:
                if game.behavior_signals is None:
                    with perf_span("coach.scan_missing_behavior_game", game_id=game.id):
                        signals = await asyncio.to_thread(scan_game, game)
                    with perf_span("coach.save_game_signals", game_id=game.id):
                        await asyncio.to_thread(
                            save_game_behavior_signals,
                            game.id,
                            user_id,
                            behavior_signals_to_json(signals),
                        )
                    reprocessed_games += 1
                else:
                    signals = behavior_signals_from_json(game.behavior_signals)
                game_signals.append(signals)
        perf_event(
            "coach.behavior_game_signals",
            games=len(games),
            reprocessed_games=reprocessed_games,
        )
        with perf_span("coach.build_behavior_model", games=len(games)):
            behavior = await asyncio.to_thread(
                build_behavior_model_from_signals,
                games,
                game_signals,
            )
        with perf_span("coach.save_behavior_cache"):
            await asyncio.to_thread(save_behavior_cache, user_id, fingerprint, behavior)

    with perf_span("coach.build_context"):
        return CoachContextBuilder().build(
            question=request.message,
            history=request.history,
            games=games,
            profile=profile,
            behavior=behavior,
        )


@router.post("/chat", response_model=CoachChatResponse)
async def chat_with_coach(
    request: CoachChatRequest,
    user_id: str = Depends(get_current_user_id),
) -> CoachChatResponse:
    with perf_context("coach"):
        context = await _build_context(request, user_id)
        with perf_span("coach.generate_reply"):
            reply = await asyncio.to_thread(
                generate_coach_reply,
                message=request.message,
                history=request.history,
                context_text=context.context_text,
            )
        return CoachChatResponse(message=reply)


@router.post("/chat/stream")
async def stream_chat_with_coach(
    request: CoachChatRequest,
    user_id: str = Depends(get_current_user_id),
) -> StreamingResponse:
    with perf_context("coach_stream"):
        context = await _build_context(request, user_id)

        def chunks() -> Iterator[bytes]:
            try:
                with perf_span("coach.stream_reply"):
                    for text in stream_coach_reply(
                        message=request.message,
                        history=request.history,
                        context_text=context.context_text,
                    ):
                        yield f"data: {json.dumps(text)}\n\n".encode("utf-8")
            except RuntimeError:
                logger.exception("Coach stream failed after response start")
                error_text = "\n\nI could not finish that response. Please try again in a moment."
                yield f"data: {json.dumps(error_text)}\n\n".encode("utf-8")

        return StreamingResponse(
            iterate_in_threadpool(chunks()),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
