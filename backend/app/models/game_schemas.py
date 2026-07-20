from typing import Optional

from pydantic import BaseModel, Field

from app.models.schemas import GameSummary, MoveHighlight, MoveIssue, PlayerColor, TacticalEvent


class StoredGameListItem(BaseModel):
    """Lightweight row for the recent-games list."""

    id: int
    public_id: str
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


class StoredGamesAllResponse(BaseModel):
    user_id: str
    games: list[StoredGameListItem]


class StoredGamesMotifResponse(BaseModel):
    user_id: str
    motif: str
    games: list[StoredGameListItem]


class StoredGamesMetaResponse(BaseModel):
    user_id: str
    total_games: int
    latest_game_id: Optional[int] = None
    latest_game_created_at: Optional[str] = None


class StoredGameDetailResponse(BaseModel):
    """Full saved analysis — same shape as a fresh /analyze response."""

    id: int
    public_id: str
    player_color: PlayerColor
    summary: GameSummary
    issues: list[MoveIssue]
    highlights: list[MoveHighlight] = Field(default_factory=list)
    tactical_events: list[TacticalEvent] = Field(default_factory=list)
    coaching_notes: Optional[str] = None
