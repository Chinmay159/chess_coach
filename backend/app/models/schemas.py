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
    # Reserved for future natural-language coaching from an LLM.
    coaching_notes: Optional[str] = None
