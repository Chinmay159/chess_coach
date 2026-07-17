from fastapi import APIRouter, HTTPException

from app.db.behavior_cache import games_fingerprint, get_cached_behavior, save_behavior_cache
from app.db.repository import list_games_for_user
from app.models.behavior_schemas import BehaviorAnalyzeRequest, BehaviorModel
from app.services.behavior_analyzer import build_behavior_model

router = APIRouter(prefix="/behavior", tags=["behavior"])


@router.post("/analyze", response_model=BehaviorModel)
async def analyze_behavior(body: BehaviorAnalyzeRequest) -> BehaviorModel:
    """
    Build a rule-based behavioral model from all stored games for a user.
    Results are cached until the user's game archive changes.
    """
    user_id = body.user_id.strip()
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required.")

    games = list_games_for_user(user_id)
    fingerprint = games_fingerprint(games)

    cached = get_cached_behavior(user_id, fingerprint)
    if cached is not None:
        return cached

    model = build_behavior_model(games)
    save_behavior_cache(user_id, fingerprint, model)
    return model
