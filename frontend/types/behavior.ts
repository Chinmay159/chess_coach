/** Mirrors backend BehaviorModel — keep in sync with behavior_schemas.py */

export type GamePhase = "opening" | "middlegame" | "endgame";
export type RiskTakingStyle = "conservative" | "balanced" | "aggressive";

export interface TacticalPatterns {
  hanging_piece_frequency: number;
  missed_tactical_opportunities: number;
  missed_mate_opportunities?: number;
  fork_related_blunders: number;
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
  risk_taking_style: RiskTakingStyle;
  common_loss_phase: GamePhase;
}

export interface BehaviorModel {
  total_games: number;
  tactical_patterns: TacticalPatterns;
  strategic_patterns: StrategicPatterns;
  conversion_issues: ConversionIssues;
  decision_profile: DecisionProfile;
  top_behavioral_issues: string[];
  top_strength_behaviors: string[];
}

export interface BehaviorAnalyzeRequest {
  user_id: string;
}
