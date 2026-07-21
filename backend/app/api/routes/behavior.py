from fastapi import APIRouter, Depends

from app.api.auth import get_current_user_id
from app.db.behavior_cache import games_fingerprint, get_cached_behavior, save_behavior_cache
from app.db.repository import list_games_for_user, save_game_behavior_signals
from app.models.behavior_schemas import BehaviorModel
from app.services.behavior_analyzer import build_behavior_model_from_signals
from app.services.behavior_scanner import (
    behavior_signals_from_json,
    behavior_signals_to_json,
    scan_game,
)
from app.services.perf import perf_context, perf_event, perf_span

router = APIRouter(prefix="/behavior", tags=["behavior"])


@router.post("/analyze", response_model=BehaviorModel)
async def analyze_behavior(
    user_id: str = Depends(get_current_user_id),
) -> BehaviorModel:
    """
    Build a rule-based behavioral model from stored per-game behavior signals.
    Missing legacy game signals are generated once and persisted.
    """
    with perf_context("behavior"):
        with perf_span("behavior.list_games"):
            games = list_games_for_user(user_id)
        with perf_span("behavior.fingerprint", games=len(games)):
            fingerprint = games_fingerprint(games)

        with perf_span("behavior.cache_lookup"):
            cached = get_cached_behavior(user_id, fingerprint)
        perf_event("behavior.cache_result", hit=cached is not None)
        if cached is not None:
            return cached

        game_signals = []
        reprocessed_games = 0
        with perf_span("behavior.load_game_signals", games=len(games)):
            for game in games:
                if game.behavior_signals is None:
                    with perf_span("behavior.scan_missing_game", game_id=game.id):
                        signals = scan_game(game)
                    with perf_span("behavior.save_game_signals", game_id=game.id):
                        save_game_behavior_signals(
                            game.id,
                            user_id,
                            behavior_signals_to_json(signals),
                        )
                    reprocessed_games += 1
                else:
                    signals = behavior_signals_from_json(game.behavior_signals)
                game_signals.append(signals)
        perf_event(
            "behavior.game_signals",
            games=len(games),
            reprocessed_games=reprocessed_games,
        )

        with perf_span("behavior.build_behavior_model", games=len(games)):
            model = build_behavior_model_from_signals(games, game_signals)
        with perf_span("behavior.save_cache"):
            save_behavior_cache(user_id, fingerprint, model)
        return model
