/** Mirrors backend enums and response shapes — keep in sync with FastAPI models. */

export type PlayerColor = "white" | "black";

export type MistakeCategory = "inaccuracy" | "mistake" | "blunder";

export type MoveHighlightCategory = "spectacular";

export interface TacticalConsequence {
  material_swing_cp?: number | null;
  evaluation_swing_cp?: number | null;
  eval_after_move_cp?: number | null;
  forced_mate: boolean;
  wins_piece: boolean;
  creates_major_threat: boolean;
}

export interface TacticalEvidence {
  best_move?: string | null;
  engine_line: string[];
  validation_line: string[];
  deterministic_reasons: string[];
}

export interface TacticalRelevance {
  confidence: number;
  importance: number;
  coaching_relevance: number;
  is_primary_idea: boolean;
}

export interface TacticalEvent {
  motif: string;
  player_interaction: string;
  legacy_tag?: string | null;
  move: string;
  move_number: number;
  ply: number;
  color: "white" | "black";
  position_before: string;
  position_after: string;
  involved_squares: string[];
  involved_pieces: string[];
  consequence: TacticalConsequence;
  evidence: TacticalEvidence;
  relevance: TacticalRelevance;
  note?: string | null;
  supporting_motifs: string[];
}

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
  tactical_events?: TacticalEvent[];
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
  tactical_events?: TacticalEvent[];
  stored_game_id?: number | null;
  stored_game_public_id?: string | null;
  coaching_notes?: string | null;
}

export interface ApiErrorBody {
  detail?: string | { msg: string }[];
}
