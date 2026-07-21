/** Mirrors backend BehaviorModel — keep in sync with behavior_schemas.py */

export type GamePhase = "opening" | "middlegame" | "endgame";
export type RiskTakingStyle = "conservative" | "balanced" | "aggressive";

export interface TacticalPatterns {
  hanging_piece_frequency: number;
  missed_tactical_opportunities: number;
  missed_mate_opportunities?: number;
  fork_related_blunders: number;
}

export interface TacticalMotifRates {
  checkmate: number;
  fork: number;
  pin: number;
  skewer: number;
  hanging_piece: number;
  back_rank_tactic: number;
  promotion_tactic: number;
  discovered_attack: number;
}

export interface AdvancedTacticalMotifRates {
  removal_of_defender: number;
  interference: number;
  overload: number;
  sacrifice: number;
  double_check: number;
  trapped_piece: number;
}

export interface StrategicPatterns {
  development_delay_rate: number;
  king_safety_issues: number;
  center_control_issues: number;
}

export interface ConversionIssues {
  won_positions_lost_rate: number;
  drawn_positions_lost_rate?: number;
  drawn_positions_lost_evidence?: Record<string, unknown>[];
  drawn_positions_lost_eligible_games?: number;
}

export interface DecisionProfile {
  aggressiveness_score: number;
  forcing_move_rate?: number;
  risk_taking_style: RiskTakingStyle;
  common_loss_phase: GamePhase;
}

export interface StyleDimension {
  score: number;
  confidence: number;
  evidence_count: number;
  games_with_evidence: number;
  trend: string;
}

export interface StyleRateMetric {
  rate: number;
  opportunities: number;
  choices_matching_tendency: number;
  games_with_evidence: number;
  confidence: number;
  trend: string;
}

export interface GameStateStyle {
  simplification_rate: number;
  simplification_choices: number;
  simplification_opportunities: number;
  simplification_games_with_evidence?: number;
  forcing_move_rate: number;
  forcing_move_choices: number;
  forcing_move_opportunities: number;
  forcing_move_games_with_evidence?: number;
  risk_rate: number;
  risk_choices: number;
  risk_opportunities: number;
  risk_games_with_evidence?: number;
  initiative_rate: number;
  initiative_choices: number;
  initiative_opportunities: number;
  initiative_games_with_evidence?: number;
  tactical_rate: number;
  tactical_choices: number;
  tactical_opportunities: number;
  tactical_games_with_evidence?: number;
  counterplay_rate: number;
  counterplay_choices: number;
  counterplay_opportunities: number;
  counterplay_games_with_evidence?: number;
  sacrifice_rate: number;
  sacrifice_choices: number;
  sacrifice_opportunities: number;
  sacrifice_games_with_evidence?: number;
  queen_trade_rate: number;
  queen_trade_choices: number;
  queen_trade_opportunities: number;
  queen_trade_games_with_evidence?: number;
  confidence: number;
}

export interface PlayStyleProfile {
  core_dimensions: {
    aggressiveness: StyleDimension;
    initiative_seeking: StyleDimension;
    risk_taking: StyleDimension;
    tactical_preference: StyleDimension;
  };
  decision_tendencies: {
    simplification: StyleRateMetric;
    queen_trades: StyleRateMetric;
    forcing_moves: StyleRateMetric;
    sacrifice_tendency: StyleRateMetric;
    counterplay: StyleRateMetric;
  };
  game_state_behavior: {
    ahead: GameStateStyle;
    equal: GameStateStyle;
    behind: GameStateStyle;
  };
  style_summary: string;
}

export interface PlayerInsightEvidence {
  count: number;
  games_affected: number;
  total_games: number;
  total_player_moves: number;
  severity_cp: number;
  phase?: GamePhase | null;
  recent_count: number;
  earlier_count: number;
  sample_warning?: string | null;
}

export interface PlayerInsight {
  kind: string;
  category: string;
  key: string;
  title: string;
  pattern: string;
  evidence: string;
  interpretation: string;
  recommendation: string;
  confidence: number;
  score: number;
  trend: "improving" | "worsening" | "stable" | "newly_emerging" | "insufficient_data" | string;
  maturity?: "established" | "emerging" | string;
  evidence_details: PlayerInsightEvidence;
}

export interface BehaviorModel {
  total_games: number;
  tactical_patterns: TacticalPatterns;
  tactical_motif_rates: TacticalMotifRates;
  advanced_tactical_motif_rates?: AdvancedTacticalMotifRates;
  tactical_motif_interaction_rates?: Record<string, Record<string, number>>;
  strategic_patterns: StrategicPatterns;
  conversion_issues: ConversionIssues;
  decision_profile: DecisionProfile;
  play_style?: PlayStyleProfile;
  top_behavioral_issues: string[];
  top_strength_behaviors: string[];
  weakness_insights?: PlayerInsight[];
  strength_insights?: PlayerInsight[];
  emerging_insights?: PlayerInsight[];
}

export interface BehaviorAnalyzeRequest {
  user_id: string;
}
