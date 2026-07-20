import chess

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
