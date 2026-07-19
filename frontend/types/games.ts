import type { AnalysisResponse, PlayerColor } from "@/types/analysis";

export interface StoredGameListItem {
  id: number;
  public_id: string;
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

export interface StoredGamesAllResponse {
  user_id: string;
  games: StoredGameListItem[];
}

export interface StoredGamesMotifResponse {
  user_id: string;
  motif: string;
  games: StoredGameListItem[];
}

export interface StoredGamesMetaResponse {
  user_id: string;
  total_games: number;
  latest_game_id: number | null;
  latest_game_created_at: string | null;
}

export interface StoredGameDetail extends AnalysisResponse {
  id: number;
  public_id: string;
  player_color: PlayerColor;
}
