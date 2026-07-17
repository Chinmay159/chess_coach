from fastapi import APIRouter, HTTPException

from app.db.repository import list_games_for_user
from app.models.profile_schemas import PlayerProfile, ProfileAnalyzeRequest
from app.services.profile_aggregator import build_player_profile

router = APIRouter(prefix="/profile", tags=["profile"])


@router.post("/analyze", response_model=PlayerProfile)
async def analyze_player_profile(body: ProfileAnalyzeRequest) -> PlayerProfile:
    """
    Aggregate all stored games for a user into a deterministic player profile.
    """
    user_id = body.user_id.strip()
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required.")

    games = list_games_for_user(user_id)
    return build_player_profile(games)
