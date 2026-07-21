from fastapi import APIRouter, Depends

from app.api.auth import get_current_user_id
from app.db.repository import list_games_for_user
from app.models.profile_schemas import PlayerProfile
from app.services.perf import perf_context, perf_span
from app.services.profile_aggregator import build_player_profile

router = APIRouter(prefix="/profile", tags=["profile"])


@router.post("/analyze", response_model=PlayerProfile)
async def analyze_player_profile(
    user_id: str = Depends(get_current_user_id),
) -> PlayerProfile:
    """
    Aggregate all stored games for a user into a deterministic player profile.
    """
    with perf_context("profile"):
        with perf_span("profile.list_games"):
            games = list_games_for_user(user_id)
        with perf_span("profile.build_player_profile", games=len(games)):
            return build_player_profile(games)
