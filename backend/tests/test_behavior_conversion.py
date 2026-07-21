from app.db.repository import StoredGame
from app.models.schemas import GameSummary, MistakeCategory, MoveIssue
from app.services.behavior_analyzer import _conversion_position_counts


def _issue(
    *,
    move_number: int,
    ply: int,
    before: int,
    after: int,
    category: MistakeCategory = MistakeCategory.INACCURACY,
) -> MoveIssue:
    return MoveIssue(
        move_number=move_number,
        ply=ply,
        color="white",
        player_move="Nf3",
        best_move="Nc3",
        eval_before_cp=before,
        eval_after_best_cp=before,
        eval_after_played_cp=after,
        centipawn_loss=abs(before - after),
        category=category,
    )


def _game(game_id: int, issues: list[MoveIssue], result: str = "0-1") -> StoredGame:
    return StoredGame(
        id=game_id,
        public_id=f"game-{game_id}",
        user_id="user",
        pgn_text='[White "You"]\n[Black "Them"]\n[Result "0-1"]\n\n1. e4 e5 2. Nf3 Nc6 *',
        player_color="white",
        summary=GameSummary(white="You", black="Them", result=result, total_moves=20),
        issues=issues,
        highlights=[],
        tactical_events=[],
        created_at="2026-07-20T00:00:00+00:00",
    )


def test_single_equal_snapshot_does_not_count_as_drawn_position_loss():
    game = _game(
        1,
        [
            _issue(
                move_number=16,
                ply=31,
                before=20,
                after=-260,
                category=MistakeCategory.BLUNDER,
            )
        ],
    )

    _winning_eligible, _winning_lost, drawn_eligible, drawn_lost, evidence = _conversion_position_counts([game])

    assert drawn_eligible == 0
    assert drawn_lost == 0
    assert evidence == []


def test_sustained_drawn_middlegame_collapse_counts_when_game_is_lost():
    game = _game(
        2,
        [
            _issue(move_number=12, ply=23, before=30, after=40),
            _issue(move_number=15, ply=29, before=35, after=20),
            _issue(
                move_number=18,
                ply=35,
                before=25,
                after=-260,
                category=MistakeCategory.BLUNDER,
            ),
        ],
    )

    _winning_eligible, _winning_lost, drawn_eligible, drawn_lost, evidence = _conversion_position_counts([game])

    assert drawn_eligible == 1
    assert drawn_lost == 1
    assert evidence[0]["collapse_move_number"] == 18
    assert evidence[0]["eval_before_cp"] == 25
    assert evidence[0]["eval_after_cp"] == -260


def test_previously_winning_game_is_not_counted_as_drawn_position_loss():
    game = _game(
        3,
        [
            _issue(move_number=12, ply=23, before=260, after=230),
            _issue(move_number=15, ply=29, before=30, after=20),
            _issue(
                move_number=18,
                ply=35,
                before=25,
                after=-260,
                category=MistakeCategory.BLUNDER,
            ),
        ],
    )

    winning_eligible, winning_lost, drawn_eligible, drawn_lost, _evidence = _conversion_position_counts([game])

    assert winning_eligible == 1
    assert winning_lost == 1
    assert drawn_eligible == 0
    assert drawn_lost == 0
