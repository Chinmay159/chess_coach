from fastapi import APIRouter, Depends

from app.api.auth import get_current_user_id
from app.db.behavior_cache import games_fingerprint, get_cached_behavior, save_behavior_cache
from app.db.repository import list_games_for_user
from app.models.behavior_schemas import BehaviorModel
from app.services.behavior_analyzer import build_behavior_model
from app.services.perf import perf_context, perf_event, perf_span

router = APIRouter(prefix="/behavior", tags=["behavior"])


@router.post("/analyze", response_model=BehaviorModel)
async def analyze_behavior(
    user_id: str = Depends(get_current_user_id),
) -> BehaviorModel:
    """
    Build a rule-based behavioral model from all stored games for a user.
    Results are cached until the user's game archive changes.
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

        with perf_span("behavior.build_behavior_model", games=len(games)):
            model = build_behavior_model(games)
        with perf_span("behavior.save_cache"):
            save_behavior_cache(user_id, fingerprint, model)
        return model
