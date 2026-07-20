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
    checkmate: float
    fork: float
    pin: float
    skewer: float
    hanging_piece: float
    back_rank_tactic: float
    promotion_tactic: float
    discovered_attack: float


class AdvancedTacticalMotifRates(BaseModel):
    removal_of_defender: float = 0.0
    interference: float = 0.0
    overload: float = 0.0
    sacrifice: float = 0.0
    double_check: float = 0.0
    trapped_piece: float = 0.0


class StrategicPatterns(BaseModel):
    development_delay_rate: float
    king_safety_issues: float
    center_control_issues: float


class ConversionIssues(BaseModel):
    won_positions_lost_rate: float


class DecisionProfile(BaseModel):
    aggressiveness_score: float
    forcing_move_rate: float = 0.0
    risk_taking_style: RiskTakingStyle
    common_loss_phase: GamePhase


class BehaviorModel(BaseModel):
    total_games: int
    tactical_patterns: TacticalPatterns
    tactical_motif_rates: TacticalMotifRates
    advanced_tactical_motif_rates: AdvancedTacticalMotifRates = Field(default_factory=AdvancedTacticalMotifRates)
    strategic_patterns: StrategicPatterns
    conversion_issues: ConversionIssues
    decision_profile: DecisionProfile
    top_behavioral_issues: list[str]
    top_strength_behaviors: list[str]
