from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.models.insight_schemas import PlayerInsight


class GamePhase(str, Enum):
    OPENING = "opening"
    MIDDLEGAME = "middlegame"
    ENDGAME = "endgame"


class ProfileAnalyzeRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=128)


class DailyMetrics(BaseModel):
    date: str
    avg_inaccuracy: float
    avg_blunder: float
    avg_mistake: float
    total_games: int


class WinningPositionConversionMetric(BaseModel):
    eligible_games: int = 0
    converted_games: int = 0
    failed_games: int = 0
    rate: Optional[float] = None


class PlayerProfile(BaseModel):
    total_games: int
    spectacular_moves: int = 0
    winning_position_conversion: WinningPositionConversionMetric = Field(
        default_factory=WinningPositionConversionMetric
    )
    win_rate: float = 0.0
    most_common_mistake: Optional[str] = None
    avg_centipawn_loss: float
    blunder_rate: float
    mistake_rate: float
    inaccuracy_rate: float
    most_common_phase_of_loss: GamePhase
    common_patterns: list[str]
    strengths: list[str]
    weaknesses: list[str]
    strength_insights: list[PlayerInsight] = Field(default_factory=list)
    weakness_insights: list[PlayerInsight] = Field(default_factory=list)
    emerging_insights: list[PlayerInsight] = Field(default_factory=list)
    error_trend: list[DailyMetrics] = Field(default_factory=list)
