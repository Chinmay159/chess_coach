import io
from typing import Optional

import chess
import chess.pgn

from app.models.schemas import GameSummary


def parse_pgn_game(pgn_text: str) -> tuple[chess.pgn.Game, GameSummary]:
    """
    Read the first game from a PGN string.
    Multi-game PGN files are supported later; MVP uses game 1 only.
    """
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise ValueError("No valid chess game found in the uploaded PGN.")

    headers = game.headers
    mainline = list(game.mainline_moves())
    summary = GameSummary(
        white=headers.get("White", "Unknown"),
        black=headers.get("Black", "Unknown"),
        event=headers.get("Event"),
        result=headers.get("Result"),
        total_moves=(len(mainline) + 1) // 2,
    )
    return game, summary


def game_board(game: chess.pgn.Game) -> chess.Board:
    """Replay the game on a board (caller pushes moves as needed)."""
    return game.board()
