from enum import Enum
from pydantic import BaseModel, Field

from app.models.insight_schemas import PlayerInsight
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
    drawn_positions_lost_rate: float = 0.0
    drawn_positions_lost_evidence: list[dict] = Field(default_factory=list)
    drawn_positions_lost_eligible_games: int = 0


class DecisionProfile(BaseModel):
    aggressiveness_score: float
    forcing_move_rate: float = 0.0
    risk_taking_style: RiskTakingStyle
    common_loss_phase: GamePhase


class StyleDimension(BaseModel):
    score: float = 0.0
    confidence: float = 0.0
    evidence_count: int = 0
    games_with_evidence: int = 0
    trend: str = "insufficient_data"


class StyleRateMetric(BaseModel):
    rate: float = 0.0
    opportunities: int = 0
    choices_matching_tendency: int = 0
    games_with_evidence: int = 0
    confidence: float = 0.0
    trend: str = "insufficient_data"


class GameStateStyle(BaseModel):
    simplification_rate: float = 0.0
    simplification_choices: int = 0
    simplification_opportunities: int = 0
    simplification_games_with_evidence: int = 0
    forcing_move_rate: float = 0.0
    forcing_move_choices: int = 0
    forcing_move_opportunities: int = 0
    forcing_move_games_with_evidence: int = 0
    risk_rate: float = 0.0
    risk_choices: int = 0
    risk_opportunities: int = 0
    risk_games_with_evidence: int = 0
    initiative_rate: float = 0.0
    initiative_choices: int = 0
    initiative_opportunities: int = 0
    initiative_games_with_evidence: int = 0
    tactical_rate: float = 0.0
    tactical_choices: int = 0
    tactical_opportunities: int = 0
    tactical_games_with_evidence: int = 0
    counterplay_rate: float = 0.0
    counterplay_choices: int = 0
    counterplay_opportunities: int = 0
    counterplay_games_with_evidence: int = 0
    sacrifice_rate: float = 0.0
    sacrifice_choices: int = 0
    sacrifice_opportunities: int = 0
    sacrifice_games_with_evidence: int = 0
    queen_trade_rate: float = 0.0
    queen_trade_choices: int = 0
    queen_trade_opportunities: int = 0
    queen_trade_games_with_evidence: int = 0
    confidence: float = 0.0


class CoreStyleDimensions(BaseModel):
    aggressiveness: StyleDimension = Field(default_factory=StyleDimension)
    initiative_seeking: StyleDimension = Field(default_factory=StyleDimension)
    risk_taking: StyleDimension = Field(default_factory=StyleDimension)
    tactical_preference: StyleDimension = Field(default_factory=StyleDimension)


class DecisionTendencies(BaseModel):
    simplification: StyleRateMetric = Field(default_factory=StyleRateMetric)
    queen_trades: StyleRateMetric = Field(default_factory=StyleRateMetric)
    forcing_moves: StyleRateMetric = Field(default_factory=StyleRateMetric)
    sacrifice_tendency: StyleRateMetric = Field(default_factory=StyleRateMetric)
    counterplay: StyleRateMetric = Field(default_factory=StyleRateMetric)


class GameStateBehavior(BaseModel):
    ahead: GameStateStyle = Field(default_factory=GameStateStyle)
    equal: GameStateStyle = Field(default_factory=GameStateStyle)
    behind: GameStateStyle = Field(default_factory=GameStateStyle)


class PlayStyleProfile(BaseModel):
    core_dimensions: CoreStyleDimensions = Field(default_factory=CoreStyleDimensions)
    decision_tendencies: DecisionTendencies = Field(default_factory=DecisionTendencies)
    game_state_behavior: GameStateBehavior = Field(default_factory=GameStateBehavior)
    style_summary: str = "Not enough style evidence yet."


class BehaviorModel(BaseModel):
    total_games: int
    tactical_patterns: TacticalPatterns
    tactical_motif_rates: TacticalMotifRates
    advanced_tactical_motif_rates: AdvancedTacticalMotifRates = Field(default_factory=AdvancedTacticalMotifRates)
    tactical_motif_interaction_rates: dict[str, dict[str, float]] = Field(default_factory=dict)
    strategic_patterns: StrategicPatterns
    conversion_issues: ConversionIssues
    decision_profile: DecisionProfile
    play_style: PlayStyleProfile = Field(default_factory=PlayStyleProfile)
    top_behavioral_issues: list[str]
    top_strength_behaviors: list[str]
    weakness_insights: list[PlayerInsight] = Field(default_factory=list)
    strength_insights: list[PlayerInsight] = Field(default_factory=list)
    emerging_insights: list[PlayerInsight] = Field(default_factory=list)
