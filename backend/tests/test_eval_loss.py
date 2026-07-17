"""Unit tests for adjusted centipawn-loss logic."""

from app.services.stockfish_analyzer import (
    EvalSnapshot,
    MATE_CP,
    _effective_centipawn_loss,
)


def test_winning_mate_faster_is_not_penalized():
    best = EvalSnapshot(cp=MATE_CP - 6, mate=6)
    played = EvalSnapshot(cp=MATE_CP - 4, mate=4)
    assert _effective_centipawn_loss(best, played) == 0


def test_winning_mate_slower_is_soft_penalty():
    best = EvalSnapshot(cp=MATE_CP - 4, mate=4)
    played = EvalSnapshot(cp=MATE_CP - 8, mate=8)
    loss = _effective_centipawn_loss(best, played)
    assert 0 < loss <= 80


def test_winning_to_losing_is_full_penalty():
    best = EvalSnapshot(cp=MATE_CP - 6, mate=6)
    played = EvalSnapshot(cp=-MATE_CP + 4, mate=-4)
    loss = _effective_centipawn_loss(best, played)
    assert loss >= 19_000


def test_winning_cp_to_winning_cp_is_capped():
    best = EvalSnapshot(cp=800, mate=None)
    played = EvalSnapshot(cp=400, mate=None)
    loss = _effective_centipawn_loss(best, played)
    assert loss == 80


def test_winning_cp_to_losing_cp_is_full_penalty():
    best = EvalSnapshot(cp=800, mate=None)
    played = EvalSnapshot(cp=-300, mate=None)
    loss = _effective_centipawn_loss(best, played)
    assert loss == 1100
