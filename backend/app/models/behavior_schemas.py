from enum import Enum

from pydantic import BaseModel, Field

from app.models.profile_schemas import GamePhase


class RiskTakingStyle(str, Enum):
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"


class BehaviorAnalyzeRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=128)


class TacticalPatterns(BaseModel):
    hanging_piece_frequency: float
    missed_tactical_opportunities: float
    missed_mate_opportunities: float
    fork_related_blunders: float


class TacticalMotifRates(BaseModel):
    fork: float
    pin: float
    skewer: float
    double_attack: float
    discovered_attack: float
    discovered_check: float
    double_check: float
    deflection: float
    decoy_attraction: float
    removal_of_defender: float
    overloading: float
    interference: float
    clearance: float
    zwischenzug: float
    trapped_piece: float
    hanging_piece: float
    back_rank_tactic: float
    mating_net: float
    promotion_tactic: float
    sacrifice: float


class StrategicPatterns(BaseModel):
    development_delay_rate: float
    king_safety_issues: float
    center_control_issues: float


class ConversionIssues(BaseModel):
    won_positions_lost_rate: float


class DecisionProfile(BaseModel):
    aggressiveness_score: float
    risk_taking_style: RiskTakingStyle
    common_loss_phase: GamePhase


class BehaviorModel(BaseModel):
    total_games: int
    tactical_patterns: TacticalPatterns
    tactical_motif_rates: TacticalMotifRates
    strategic_patterns: StrategicPatterns
    conversion_issues: ConversionIssues
    decision_profile: DecisionProfile
    top_behavioral_issues: list[str]
    top_strength_behaviors: list[str]
