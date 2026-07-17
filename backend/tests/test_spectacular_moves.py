"""Unit tests for strict Spectacular move detection."""

import chess

from app.services.stockfish_analyzer import (
    EvalSnapshot,
    _is_spectacular_move,
)


def _board_with_material(include_white_bishop: bool = True) -> chess.Board:
    board = chess.Board(None)
    board.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.E8, chess.Piece(chess.KING, chess.BLACK))
    if include_white_bishop:
        board.set_piece_at(chess.C4, chess.Piece(chess.BISHOP, chess.WHITE))
    return board


def test_spectacular_requires_good_sacrifice_from_non_winning_position():
    before = _board_with_material(include_white_bishop=True)
    after = _board_with_material(include_white_bishop=False)

    spectacular, sacrifice = _is_spectacular_move(
        board_before=before,
        board_after=after,
        player_color="white",
        eval_before=EvalSnapshot(cp=40, mate=None),
        eval_after_played=EvalSnapshot(cp=80, mate=None),
        centipawn_loss=0,
    )

    assert spectacular is True
    assert sacrifice == 300


def test_spectacular_rejects_position_that_was_already_winning():
    before = _board_with_material(include_white_bishop=True)
    after = _board_with_material(include_white_bishop=False)

    spectacular, _ = _is_spectacular_move(
        board_before=before,
        board_after=after,
        player_color="white",
        eval_before=EvalSnapshot(cp=450, mate=None),
        eval_after_played=EvalSnapshot(cp=500, mate=None),
        centipawn_loss=0,
    )

    assert spectacular is False


def test_spectacular_rejects_bad_sacrifice():
    before = _board_with_material(include_white_bishop=True)
    after = _board_with_material(include_white_bishop=False)

    spectacular, _ = _is_spectacular_move(
        board_before=before,
        board_after=after,
        player_color="white",
        eval_before=EvalSnapshot(cp=20, mate=None),
        eval_after_played=EvalSnapshot(cp=-220, mate=None),
        centipawn_loss=240,
    )

    assert spectacular is False
