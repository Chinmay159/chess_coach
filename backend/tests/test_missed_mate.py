"""Unit tests for missed-mate issue annotations."""

from app.services.stockfish_analyzer import (
    EvalSnapshot,
    _mate_like_centipawn_loss,
    _missed_mate_note,
)


def test_missed_mate_note_when_mate_becomes_losing():
    note = _missed_mate_note(
        best=EvalSnapshot(cp=9998, mate=2),
        played=EvalSnapshot(cp=-250, mate=None),
    )
    assert note == "You had mate on the board, but this move turned it into a losing position."


def test_no_missed_mate_note_when_still_winning():
    note = _missed_mate_note(
        best=EvalSnapshot(cp=9998, mate=2),
        played=EvalSnapshot(cp=500, mate=None),
    )
    assert note is None


def test_mate_like_position_still_winning_gets_capped_loss():
    loss = _mate_like_centipawn_loss(
        best=EvalSnapshot(cp=9998, mate=None),
        played=EvalSnapshot(cp=45, mate=None),
    )
    assert loss == 80


def test_mate_like_position_falling_to_draw_is_marked_missed_mate():
    note = _missed_mate_note(
        best=EvalSnapshot(cp=9998, mate=None),
        played=EvalSnapshot(cp=0, mate=None),
    )
    loss = _mate_like_centipawn_loss(
        best=EvalSnapshot(cp=9998, mate=None),
        played=EvalSnapshot(cp=0, mate=None),
    )
    assert note == "You had mate on the board, but this move turned it into a losing position."
    assert loss is None
