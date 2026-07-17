"""Unit tests for unfinished-game result inference."""

from app.services.stockfish_analyzer import EvalSnapshot, _infer_unfinished_result


def test_white_winning_unfinished_game_is_marked_win():
    result = _infer_unfinished_result("white", EvalSnapshot(cp=260, mate=None))
    assert result == "1-0"


def test_black_winning_unfinished_game_is_marked_win():
    result = _infer_unfinished_result("black", EvalSnapshot(cp=260, mate=None))
    assert result == "0-1"


def test_losing_unfinished_game_is_marked_loss():
    result = _infer_unfinished_result("white", EvalSnapshot(cp=-260, mate=None))
    assert result == "0-1"


def test_equal_unfinished_game_is_marked_draw():
    result = _infer_unfinished_result("black", EvalSnapshot(cp=40, mate=None))
    assert result == "1/2-1/2"


def test_small_advantage_unfinished_game_is_still_marked_draw():
    result = _infer_unfinished_result("white", EvalSnapshot(cp=160, mate=None))
    assert result == "1/2-1/2"


def test_forced_mate_counts_as_decisive():
    result = _infer_unfinished_result("black", EvalSnapshot(cp=9990, mate=3))
    assert result == "0-1"
