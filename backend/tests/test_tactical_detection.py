import chess

from app.services.stockfish_analyzer import (
    _legacy_candidate_detector,
    _pin_contexts,
    _pin_exposes_material_loss,
    _skewer_context,
)
from app.services.tactical_detection import (
    TacticalCandidate,
    TacticalContext,
    TacticalDetector,
    detect_tactical_events,
)


def _context(centipawn_loss: int = 180) -> TacticalContext:
    board = chess.Board()
    move = chess.Move.from_uci("e2e4")
    board_after = board.copy(stack=False)
    board_after.push(move)
    return TacticalContext(
        board_before=board,
        board_after_played=board_after,
        played_move=move,
        best_move=move,
        opponent_reply=None,
        player=chess.WHITE,
        color_name="white",
        move_number=1,
        ply=1,
        eval_before_cp=20,
        eval_after_best_cp=80,
        eval_after_played_cp=80 - centipawn_loss,
        centipawn_loss=centipawn_loss,
        category="mistake",
    )


def test_pipeline_rejects_low_consequence_candidate():
    context = _context(centipawn_loss=20)

    def detect(_context):
        return [
            TacticalCandidate(
                motif="double_check",
                note="A double check exists, but it did not matter.",
                interaction="missed",
                move=context.played_move,
                board_before=context.board_before,
                board_after=context.board_after_played,
            )
        ]

    result = detect_tactical_events(context, [TacticalDetector("double_check", detect)], debug=True)

    assert result.events == []
    assert result.debug_candidates[0]["accepted"] is False
    assert any(
        "move outcome was too small" in reason
        for reason in result.debug_candidates[0]["rejectionReasons"]
    )


def test_pipeline_emits_legacy_tags_from_structured_events():
    context = _context()

    def detect(_context):
        return [
            TacticalCandidate(
                motif="fork",
                note="Your move allowed a fork.",
                interaction="allowed",
                move=context.played_move,
                board_before=context.board_before,
                board_after=context.board_after_played,
                material_swing_cp=300,
                wins_piece=True,
            )
        ]

    result = detect_tactical_events(context, [TacticalDetector("fork", detect)])

    assert result.tags == ["missed_fork"]
    assert result.notes == ["Your move allowed a fork."]
    assert result.events[0].motif == "fork"
    assert result.events[0].player_interaction == "allowed"


def test_pipeline_dedupes_same_consequence_as_supporting_motif():
    context = _context()

    def detect(_context):
        return [
            TacticalCandidate(
                motif="removal_of_defender",
                note="The defender was removed.",
                interaction="missed",
                move=context.played_move,
                board_before=context.board_before,
                board_after=context.board_after_played,
                involved_squares=(chess.E2, chess.E4),
                material_swing_cp=300,
                wins_piece=True,
                importance=0.75,
            ),
            TacticalCandidate(
                motif="sacrifice",
                note="The move was also a sacrifice.",
                interaction="missed",
                move=context.played_move,
                board_before=context.board_before,
                board_after=context.board_after_played,
                involved_squares=(chess.E2, chess.E4),
                material_swing_cp=300,
                wins_piece=True,
                importance=0.5,
            ),
        ]

    result = detect_tactical_events(context, [TacticalDetector("combo", detect)])

    assert len(result.events) == 1
    assert result.events[0].motif == "removal_of_defender"
    assert result.events[0].supporting_motifs == ["sacrifice"]


def test_engine_approved_played_tactic_emits_found_candidate():
    board = chess.Board(None)
    board.set_piece_at(chess.H1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.E8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.A8, chess.Piece(chess.QUEEN, chess.BLACK))
    board.set_piece_at(chess.B5, chess.Piece(chess.KNIGHT, chess.WHITE))
    board.turn = chess.WHITE
    move = chess.Move.from_uci("b5c7")
    board_after = board.copy(stack=False)
    board_after.push(move)
    context = TacticalContext(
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
        eval_after_best_cp=500,
        eval_after_played_cp=500,
        centipawn_loss=0,
        category="ok",
        pv=(move,),
    )

    candidates = _legacy_candidate_detector(context)

    assert any(
        candidate.motif == "fork" and candidate.interaction == "found"
        for candidate in candidates
    )


def test_rook_pinned_to_king_is_pin_not_skewer():
    board = chess.Board(None)
    board.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.E2, chess.Piece(chess.ROOK, chess.WHITE))
    board.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.D8, chess.Piece(chess.QUEEN, chess.BLACK))
    board.turn = chess.BLACK

    move = chess.Move.from_uci("d8e8")
    board_after = board.copy(stack=False)
    board_after.push(move)
    pin = _pin_contexts(board_after, chess.WHITE).get(chess.E2)

    assert pin is not None
    assert pin.anchor_piece.piece_type == chess.KING
    assert _pin_exposes_material_loss(board_after, pin, chess.WHITE)
    assert _skewer_context(board, move, chess.BLACK) is None


def test_higher_value_front_piece_classifies_as_skewer():
    board = chess.Board(None)
    board.set_piece_at(chess.H1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.B3, chess.Piece(chess.BISHOP, chess.WHITE))
    board.set_piece_at(chess.F7, chess.Piece(chess.QUEEN, chess.BLACK))
    board.set_piece_at(chess.G8, chess.Piece(chess.ROOK, chess.BLACK))
    board.turn = chess.WHITE

    context = _skewer_context(board, chess.Move.from_uci("b3c4"), chess.WHITE)

    assert context is not None
    assert context.front_piece.piece_type == chess.QUEEN
    assert context.back_piece.piece_type == chess.ROOK


def test_absolute_pin_context_is_detected():
    board = chess.Board(None)
    board.set_piece_at(chess.E1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.E2, chess.Piece(chess.BISHOP, chess.WHITE))
    board.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.E8, chess.Piece(chess.ROOK, chess.BLACK))

    pin = _pin_contexts(board, chess.WHITE).get(chess.E2)

    assert pin is not None
    assert pin.anchor_piece.piece_type == chess.KING
    assert _pin_exposes_material_loss(board, pin, chess.WHITE)


def test_relative_pin_context_is_detected_when_anchor_is_more_valuable():
    board = chess.Board(None)
    board.set_piece_at(chess.H1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.E1, chess.Piece(chess.QUEEN, chess.WHITE))
    board.set_piece_at(chess.E2, chess.Piece(chess.KNIGHT, chess.WHITE))
    board.set_piece_at(chess.E8, chess.Piece(chess.ROOK, chess.BLACK))

    pin = _pin_contexts(board, chess.WHITE).get(chess.E2)

    assert pin is not None
    assert pin.anchor_piece.piece_type == chess.QUEEN
    assert _pin_exposes_material_loss(board, pin, chess.WHITE)


def test_similar_line_geometry_without_value_order_is_not_tactic():
    board = chess.Board(None)
    board.set_piece_at(chess.H1, chess.Piece(chess.KING, chess.WHITE))
    board.set_piece_at(chess.A8, chess.Piece(chess.KING, chess.BLACK))
    board.set_piece_at(chess.E1, chess.Piece(chess.QUEEN, chess.WHITE))
    board.set_piece_at(chess.E2, chess.Piece(chess.ROOK, chess.WHITE))
    board.set_piece_at(chess.D8, chess.Piece(chess.QUEEN, chess.BLACK))
    board.turn = chess.BLACK
    move = chess.Move.from_uci("d8e8")
    board_after = board.copy(stack=False)
    board_after.push(move)

    pin = _pin_contexts(board_after, chess.WHITE).get(chess.E2)

    assert pin is not None
    assert not _pin_exposes_material_loss(board_after, pin, chess.WHITE)
    assert _skewer_context(board, move, chess.BLACK) is None


def test_pin_skewer_overlap_dedupes_to_pin():
    context = _context()

    def detect(_context):
        return [
            TacticalCandidate(
                motif="skewer",
                note="Same line was classified as a skewer.",
                interaction="missed",
                move=context.played_move,
                board_before=context.board_before,
                board_after=context.board_after_played,
                involved_squares=(chess.E8, chess.E2, chess.E1),
                material_swing_cp=300,
                wins_piece=True,
                importance=0.9,
            ),
            TacticalCandidate(
                motif="pin",
                note="The front piece is pinned to the king.",
                interaction="missed",
                move=context.played_move,
                board_before=context.board_before,
                board_after=context.board_after_played,
                involved_squares=(chess.E8, chess.E2, chess.E1),
                material_swing_cp=300,
                wins_piece=True,
                importance=0.7,
            ),
        ]

    result = detect_tactical_events(context, [TacticalDetector("line", detect)])

    assert len(result.events) == 1
    assert result.events[0].motif == "pin"
    assert result.events[0].supporting_motifs == ["skewer"]
