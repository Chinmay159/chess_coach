import chess

from app.services.stockfish_analyzer import (
    _legacy_candidate_detector,
    _overload_context,
)
from app.services.tactical_detection import TacticalContext


def _overload_board() -> chess.Board:
    board = chess.Board(None)
    board.set_piece_at(chess.G1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.H5, chess.Piece(chess.QUEEN, chess.WHITE))
    board.set_piece_at(chess.F5, chess.Piece(chess.KNIGHT, chess.WHITE))
    board.set_piece_at(chess.F7, chess.Piece(chess.KNIGHT, chess.BLACK))
    board.set_piece_at(chess.D6, chess.Piece(chess.QUEEN, chess.BLACK))
    board.set_piece_at(chess.H8, chess.Piece(chess.ROOK, chess.BLACK))
    board.turn = chess.WHITE
    return board


def test_overload_detects_defender_with_two_duties_and_pv_payoff():
    board = _overload_board()
    move = chess.Move.from_uci("f5d6")
    continuation = (
        chess.Move.from_uci("f7d6"),
        chess.Move.from_uci("h5h8"),
    )

    context = _overload_context(board, move, chess.WHITE, continuation)

    assert context is not None
    assert context.defender_square == chess.F7
    assert context.first_responsibility.square == chess.D6
    assert context.lost_responsibility.square == chess.H8
    assert context.material_gain_cp >= 100
    assert context.validation_line == continuation


def test_missed_overload_detected_from_best_move():
    board = _overload_board()
    played = chess.Move.from_uci("g1f1")
    best = chess.Move.from_uci("f5d6")
    continuation = (
        chess.Move.from_uci("f7d6"),
        chess.Move.from_uci("h5h8"),
    )
    board_after_played = board.copy(stack=False)
    board_after_played.push(played)
    tactical_context = TacticalContext(
        board_before=board,
        board_after_played=board_after_played,
        played_move=played,
        best_move=best,
        opponent_reply=None,
        player=chess.WHITE,
        color_name="white",
        move_number=1,
        ply=1,
        eval_before_cp=0,
        eval_after_best_cp=500,
        eval_after_played_cp=0,
        centipawn_loss=500,
        category="blunder",
        pv=(best, *continuation),
    )

    candidates = _legacy_candidate_detector(tactical_context)

    assert any(
        candidate.motif == "overload" and candidate.interaction == "missed"
        for candidate in candidates
    )


def test_played_overload_can_be_recorded_as_found():
    board = _overload_board()
    played = chess.Move.from_uci("f5d6")
    continuation = (
        chess.Move.from_uci("f7d6"),
        chess.Move.from_uci("h5h8"),
    )
    board_after_played = board.copy(stack=False)
    board_after_played.push(played)
    tactical_context = TacticalContext(
        board_before=board,
        board_after_played=board_after_played,
        played_move=played,
        best_move=played,
        opponent_reply=continuation[0],
        player=chess.WHITE,
        color_name="white",
        move_number=1,
        ply=1,
        eval_before_cp=0,
        eval_after_best_cp=500,
        eval_after_played_cp=500,
        centipawn_loss=0,
        category="brilliant",
        pv=(played, *continuation),
    )

    candidates = _legacy_candidate_detector(tactical_context)

    assert any(
        candidate.motif == "overload" and candidate.interaction == "found"
        for candidate in candidates
    )


def test_overload_rejects_multiple_duties_without_pv_consequence():
    board = _overload_board()
    move = chess.Move.from_uci("f5d6")

    assert _overload_context(board, move, chess.WHITE, ()) is None


def test_overload_rejects_single_defensive_responsibility():
    board = _overload_board()
    board.remove_piece_at(chess.H8)
    move = chess.Move.from_uci("f5d6")
    continuation = (chess.Move.from_uci("f7d6"),)

    assert _overload_context(board, move, chess.WHITE, continuation) is None


def test_allowed_overload_uses_opponent_pv():
    board = _overload_board()
    board.turn = chess.BLACK
    played = chess.Move.from_uci("a8b8")
    opponent_reply = chess.Move.from_uci("f5d6")
    continuation = (
        chess.Move.from_uci("f7d6"),
        chess.Move.from_uci("h5h8"),
    )
    board_after_played = board.copy(stack=False)
    board_after_played.push(played)
    tactical_context = TacticalContext(
        board_before=board,
        board_after_played=board_after_played,
        played_move=played,
        best_move=played,
        opponent_reply=opponent_reply,
        player=chess.BLACK,
        color_name="black",
        move_number=1,
        ply=1,
        eval_before_cp=0,
        eval_after_best_cp=0,
        eval_after_played_cp=-500,
        centipawn_loss=500,
        category="blunder",
        pv=(played,),
        opponent_pv=(opponent_reply, *continuation),
    )

    candidates = _legacy_candidate_detector(tactical_context)

    assert any(
        candidate.motif == "overload" and candidate.interaction == "allowed"
        for candidate in candidates
    )
