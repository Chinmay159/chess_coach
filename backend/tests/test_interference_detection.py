import chess

from app.services.stockfish_analyzer import (
    _interference_context,
    _legacy_candidate_detector,
    TACTICAL_DETECTORS,
)
from app.services.tactical_detection import TacticalContext, detect_tactical_events


def _interference_board() -> chess.Board:
    board = chess.Board(None)
    board.set_piece_at(chess.H1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.F5, chess.Piece(chess.KNIGHT, chess.WHITE))
    board.set_piece_at(chess.C6, chess.Piece(chess.BISHOP, chess.WHITE))
    board.set_piece_at(chess.D8, chess.Piece(chess.ROOK, chess.BLACK))
    board.set_piece_at(chess.D6, chess.Piece(chess.QUEEN, chess.BLACK))
    board.turn = chess.WHITE
    return board


def _promotion_interference_board() -> chess.Board:
    board = chess.Board(None)
    board.set_piece_at(chess.A1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.G8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.A7, chess.Piece(chess.PAWN, chess.WHITE))
    board.set_piece_at(chess.E6, chess.Piece(chess.BISHOP, chess.WHITE))
    board.set_piece_at(chess.H7, chess.Piece(chess.ROOK, chess.BLACK))
    board.turn = chess.WHITE
    return board


def test_immediate_interference_winning_material():
    board = _interference_board()
    move = chess.Move.from_uci("c6d7")

    context = _interference_context(board, move, chess.WHITE)

    assert context is not None
    assert context.defender_square == chess.D8
    assert context.blocking_square == chess.D7
    assert context.target_square == chess.D6
    assert context.material_gain_cp >= 100


def test_interference_payoff_several_plies_later_from_pv():
    board = _interference_board()
    board.set_piece_at(chess.F7, chess.Piece(chess.KNIGHT, chess.BLACK))
    move = chess.Move.from_uci("c6d7")
    continuation = (
        chess.Move.from_uci("a8b8"),
        chess.Move.from_uci("f5d6"),
    )

    context = _interference_context(board, move, chess.WHITE, continuation)

    assert context is not None
    assert context.material_gain_cp >= 100
    assert context.validation_line == continuation


def test_promotion_path_interference_enables_direct_promotion():
    board = _promotion_interference_board()
    move = chess.Move.from_uci("e6d7")
    continuation = (
        chess.Move.from_uci("g8h8"),
        chess.Move.from_uci("a7a8q"),
    )

    context = _interference_context(board, move, chess.WHITE, continuation)

    assert context is not None
    assert context.target_piece.piece_type == chess.PAWN
    assert context.target_square == chess.A7
    assert context.material_gain_cp >= 800
    assert context.validation_line == continuation
    assert "promotion path" in context.line_function
    assert "promotes" in context.consequence_description


def test_promotion_path_interference_can_promote_several_plies_later():
    board = _promotion_interference_board()
    move = chess.Move.from_uci("e6d7")
    continuation = (
        chess.Move.from_uci("g8h8"),
        chess.Move.from_uci("a1b1"),
        chess.Move.from_uci("h8g8"),
        chess.Move.from_uci("a7a8q"),
    )

    context = _interference_context(board, move, chess.WHITE, continuation)

    assert context is not None
    assert context.validation_line == continuation


def test_promotion_path_interference_rejects_block_without_promotion_payoff():
    board = _promotion_interference_board()
    move = chess.Move.from_uci("e6d7")
    continuation = (
        chess.Move.from_uci("g8h8"),
        chess.Move.from_uci("a1b1"),
    )

    assert _interference_context(board, move, chess.WHITE, continuation) is None


def test_missed_interference_detected_from_best_move_not_played_move():
    board = _interference_board()
    played = chess.Move.from_uci("h1g1")
    best = chess.Move.from_uci("c6d7")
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
        eval_after_best_cp=300,
        eval_after_played_cp=0,
        centipawn_loss=300,
        category="blunder",
        pv=(best,),
    )

    candidates = _legacy_candidate_detector(tactical_context)

    assert any(
        candidate.motif == "interference" and candidate.interaction == "missed"
        for candidate in candidates
    )


def test_interference_rejects_line_already_blocked():
    board = _interference_board()
    board.set_piece_at(chess.D7, chess.Piece(chess.KNIGHT, chess.BLACK))
    move = chess.Move.from_uci("c6b7")

    assert _interference_context(board, move, chess.WHITE) is None


def test_interference_rejects_blocked_line_without_consequence():
    board = _interference_board()
    board.remove_piece_at(chess.F5)
    move = chess.Move.from_uci("c6d7")

    assert _interference_context(board, move, chess.WHITE) is None


def test_interference_debug_trace_for_rejected_geometry():
    board = _interference_board()
    board.remove_piece_at(chess.F5)
    move = chess.Move.from_uci("c6d7")
    board_after = board.copy(stack=False)
    board_after.push(move)
    tactical_context = TacticalContext(
        board_before=board,
        board_after_played=board_after,
        played_move=move,
        best_move=move,
        opponent_reply=None,
        player=chess.WHITE,
        color_name="white",
        move_number=1,
        ply=1,
        eval_before_cp=0,
        eval_after_best_cp=0,
        eval_after_played_cp=0,
        centipawn_loss=0,
        category="debug",
        pv=(move,),
    )

    result = detect_tactical_events(tactical_context, TACTICAL_DETECTORS, debug=True)

    rejected = [
        candidate
        for candidate in result.debug_candidates
        if candidate["motif"] == "interference" and not candidate["accepted"]
    ]
    assert rejected
    assert any("blocked line:" in reason for reason in rejected[0]["deterministicReasons"])
    assert any(
        "no concrete material consequence" in reason
        for reason in rejected[0]["rejectionReasons"]
    )
