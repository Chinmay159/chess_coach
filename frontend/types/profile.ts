/** Mirrors backend PlayerProfile — keep in sync with profile_schemas.py */

export type GamePhase = "opening" | "middlegame" | "endgame";

export interface DailyMetrics {
  date: string;
  avg_inaccuracy: number;
  avg_blunder: number;
  avg_mistake: number;
  total_games: number;
}

export interface WinningPositionConversionMetric {
  eligible_games: number;
  converted_games: number;
  failed_games: number;
  rate?: number | null;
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

export interface PlayerProfile {
  total_games: number;
  spectacular_moves?: number;
  winning_position_conversion?: WinningPositionConversionMetric;
  win_rate: number;
  most_common_mistake?: string | null;
  avg_centipawn_loss: number;
  blunder_rate: number;
  mistake_rate: number;
  inaccuracy_rate: number;
  most_common_phase_of_loss: GamePhase;
  common_patterns: string[];
  strengths: string[];
  weaknesses: string[];
  strength_insights?: PlayerInsight[];
  weakness_insights?: PlayerInsight[];
  emerging_insights?: PlayerInsight[];
  error_trend: DailyMetrics[];
}

export interface ProfileAnalyzeRequest {
  user_id: string;
}
