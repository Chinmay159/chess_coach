from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class PlayerInsightEvidence(BaseModel):
    count: int = 0
    games_affected: int = 0
    total_games: int = 0
    total_player_moves: int = 0
    severity_cp: int = 0
    phase: Optional[str] = None
    recent_count: int = 0
    earlier_count: int = 0
    sample_warning: Optional[str] = None


class PlayerInsight(BaseModel):
    kind: str
    category: str
    key: str
    title: str
    pattern: str
    evidence: str
    interpretation: str
    recommendation: str
    confidence: float
    score: float
    trend: str = "insufficient_data"
    maturity: str = "established"
    evidence_details: PlayerInsightEvidence = Field(default_factory=PlayerInsightEvidence)
