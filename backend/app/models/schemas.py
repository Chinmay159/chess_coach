from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class PlayerColor(str, Enum):
    """Which side the user played — used to filter reported issues."""

    WHITE = "white"
    BLACK = "black"


class MistakeCategory(str, Enum):
    """How bad a move was, based on centipawn loss."""

    INACCURACY = "inaccuracy"
    MISTAKE = "mistake"
    BLUNDER = "blunder"


class MoveHighlightCategory(str, Enum):
    """Positive move classifications shown separately from mistakes."""

    SPECTACULAR = "spectacular"


class TacticalConsequence(BaseModel):
    """Objective consequence that made a tactical candidate worth surfacing."""

    material_swing_cp: Optional[int] = None
    evaluation_swing_cp: Optional[int] = None
    eval_after_move_cp: Optional[int] = None
    forced_mate: bool = False
    wins_piece: bool = False
    creates_major_threat: bool = False


class TacticalEvidence(BaseModel):
    """Evidence used to validate or explain a tactical event."""

    best_move: Optional[str] = None
    engine_line: list[str] = Field(default_factory=list)
    validation_line: list[str] = Field(default_factory=list)
    deterministic_reasons: list[str] = Field(default_factory=list)


class TacticalRelevance(BaseModel):
    """Separates detection certainty from player-facing usefulness."""

    confidence: float = Field(ge=0.0, le=1.0)
    importance: float = Field(ge=0.0, le=1.0)
    coaching_relevance: float = Field(ge=0.0, le=1.0)
    is_primary_idea: bool = False


class TacticalEvent(BaseModel):
    """Normalized tactical motif event for game review and future player modeling."""

    motif: str
    player_interaction: str
    legacy_tag: Optional[str] = None
    move: str
    move_number: int
    ply: int
    color: str
    position_before: str
    position_after: str
    involved_squares: list[str] = Field(default_factory=list)
    involved_pieces: list[str] = Field(default_factory=list)
    consequence: TacticalConsequence = Field(default_factory=TacticalConsequence)
    evidence: TacticalEvidence = Field(default_factory=TacticalEvidence)
    relevance: TacticalRelevance
    note: Optional[str] = None
    supporting_motifs: list[str] = Field(default_factory=list)


class MoveIssue(BaseModel):
    """One move that lost more evaluation than our thresholds allow."""

    move_number: int = Field(..., description="Full move number (1 = first white move).")
    ply: int = Field(..., description="Half-move index (1 = first white move).")
    color: str = Field(..., description="'white' or 'black'.")
    player_move: str = Field(..., description="SAN of the move played.")
    best_move: str = Field(..., description="Engine's recommended move in SAN.")
    eval_before_cp: int = Field(..., description="Centipawn eval before the move (player perspective).")
    eval_after_best_cp: int = Field(..., description="Eval after best move (player perspective).")
    eval_after_played_cp: int = Field(..., description="Eval after played move (player perspective).")
    centipawn_loss: int = Field(..., description="How many centipawns the played move lost vs best.")
    category: MistakeCategory
    tactical_tags: list[str] = Field(default_factory=list, description="Chess tactic motifs related to this mistake.")
    missed_mate: bool = Field(default=False, description="Whether the move missed a forced mate.")
    note: Optional[str] = Field(default=None, description="Plain-language explanation for special cases.")
    notes: list[str] = Field(default_factory=list, description="All plain-language explanations for tactical tags on this move.")
    tactical_events: list[TacticalEvent] = Field(default_factory=list, description="Structured tactical events related to this mistake.")


class MoveHighlight(BaseModel):
    """One especially strong move worth calling out in the analysis."""

    move_number: int = Field(..., description="Full move number (1 = first white move).")
    ply: int = Field(..., description="Half-move index (1 = first white move).")
    color: str = Field(..., description="'white' or 'black'.")
    player_move: str = Field(..., description="SAN of the move played.")
    best_move: str = Field(..., description="Engine's recommended move in SAN.")
    eval_before_cp: int = Field(..., description="Centipawn eval before the move (player perspective).")
    eval_after_played_cp: int = Field(..., description="Eval after played move (player perspective).")
    centipawn_loss: int = Field(..., description="How close the move was to the engine's top choice.")
    sacrifice_cp: int = Field(..., description="Material given up by the move, in centipawns.")
    category: MoveHighlightCategory


class GameSummary(BaseModel):
    """High-level info about the parsed game — useful for future AI coaching."""

    white: str = "Unknown"
    black: str = "Unknown"
    event: Optional[str] = None
    result: Optional[str] = None
    total_moves: int = 0


class AnalysisResponse(BaseModel):
    """
    Structured analysis payload returned to the frontend.
    `issues` is the MVP focus; summary fields support richer coaching later.
    """

    summary: GameSummary
    issues: list[MoveIssue]
    highlights: list[MoveHighlight] = Field(default_factory=list)
    tactical_events: list[TacticalEvent] = Field(default_factory=list)
    stored_game_id: Optional[int] = None
    stored_game_public_id: Optional[str] = None
    # Reserved for future natural-language coaching from an LLM.
    coaching_notes: Optional[str] = None
