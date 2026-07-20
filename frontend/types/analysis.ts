/** Mirrors backend enums and response shapes — keep in sync with FastAPI models. */

export type PlayerColor = "white" | "black";

export type MistakeCategory = "inaccuracy" | "mistake" | "blunder";

export type MoveHighlightCategory = "spectacular";

export interface MoveIssue {
  move_number: number;
  ply: number;
  color: "white" | "black";
  player_move: string;
  best_move: string;
  eval_before_cp: number;
  eval_after_best_cp: number;
  eval_after_played_cp: number;
  centipawn_loss: number;
  category: MistakeCategory;
  tactical_tags?: string[];
  missed_mate?: boolean;
  note?: string | null;
  notes?: string[];
}

export interface MoveHighlight {
  move_number: number;
  ply: number;
  color: "white" | "black";
  player_move: string;
  best_move: string;
  eval_before_cp: number;
  eval_after_played_cp: number;
  centipawn_loss: number;
  sacrifice_cp: number;
  category: MoveHighlightCategory;
}

export interface GameSummary {
  white: string;
  black: string;
  event?: string | null;
  result?: string | null;
  total_moves: number;
}

export interface AnalysisResponse {
  summary: GameSummary;
  issues: MoveIssue[];
  highlights?: MoveHighlight[];
  coaching_notes?: string | null;
}

export interface ApiErrorBody {
  detail?: string | { msg: string }[];
}
