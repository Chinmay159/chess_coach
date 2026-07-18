/** Mirrors backend PlayerProfile — keep in sync with profile_schemas.py */

export type GamePhase = "opening" | "middlegame" | "endgame";

export interface DailyMetrics {
  date: string;
  avg_inaccuracy: number;
  avg_blunder: number;
  avg_mistake: number;
  total_games: number;
}

export interface PlayerProfile {
  total_games: number;
  spectacular_moves?: number;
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
  error_trend: DailyMetrics[];
}

export interface ProfileAnalyzeRequest {
  user_id: string;
}
