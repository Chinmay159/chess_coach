from typing import Optional

from pydantic import BaseModel

from app.models.schemas import GameSummary, MoveIssue, PlayerColor


class StoredGameListItem(BaseModel):
    """Lightweight row for the recent-games list."""

    id: int
    player_color: PlayerColor
    white: str
    black: str
    result: Optional[str] = None
    total_moves: int = 0
    issue_count: int = 0
    created_at: str


class StoredGamesListResponse(BaseModel):
    user_id: str
    games: list[StoredGameListItem]


class StoredGameDetailResponse(BaseModel):
    """Full saved analysis — same shape as a fresh /analyze response."""

    id: int
    player_color: PlayerColor
    summary: GameSummary
    issues: list[MoveIssue]
    coaching_notes: Optional[str] = None
