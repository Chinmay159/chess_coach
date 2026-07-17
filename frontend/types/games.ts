import type { AnalysisResponse, PlayerColor } from "@/types/analysis";

export interface StoredGameListItem {
  id: number;
  player_color: PlayerColor;
  white: string;
  black: string;
  result?: string | null;
  total_moves: number;
  issue_count: number;
  created_at: string;
}

export interface StoredGamesListResponse {
  user_id: string;
  games: StoredGameListItem[];
}

export interface StoredGameDetail extends AnalysisResponse {
  id: number;
  player_color: PlayerColor;
}
