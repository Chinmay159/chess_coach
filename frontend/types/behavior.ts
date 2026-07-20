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
}

export interface DecisionProfile {
  aggressiveness_score: number;
  forcing_move_rate?: number;
  risk_taking_style: RiskTakingStyle;
  common_loss_phase: GamePhase;
}

export interface BehaviorModel {
  total_games: number;
  tactical_patterns: TacticalPatterns;
  tactical_motif_rates: TacticalMotifRates;
  advanced_tactical_motif_rates?: AdvancedTacticalMotifRates;
  strategic_patterns: StrategicPatterns;
  conversion_issues: ConversionIssues;
  decision_profile: DecisionProfile;
  top_behavioral_issues: string[];
  top_strength_behaviors: string[];
}

export interface BehaviorAnalyzeRequest {
  user_id: string;
}
