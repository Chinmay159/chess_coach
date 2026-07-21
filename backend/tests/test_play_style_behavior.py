from __future__ import annotations

from app.db.repository import StoredGame
from app.models.schemas import GameSummary, MistakeCategory, MoveIssue
from app.services.behavior_analyzer import build_behavior_model, build_behavior_model_from_signals
from app.services.behavior_scanner import (
    behavior_signals_from_json,
    behavior_signals_to_json,
    scan_game,
)


def _game(
    game_id: int,
    pgn: str,
    *,
    player_color: str = "white",
    issues: list[MoveIssue] | None = None,
) -> StoredGame:
    return StoredGame(
        id=game_id,
        public_id=f"game-{game_id}",
        user_id="user",
        pgn_text=pgn,
        player_color=player_color,
        summary=GameSummary(white="You", black="Them", result="*", total_moves=1),
        issues=issues or [],
        highlights=[],
        tactical_events=[],
        created_at=f"2026-07-{game_id:02d}T00:00:00+00:00",
    )


def _issue(ply: int, before: int, after: int, category: MistakeCategory = MistakeCategory.INACCURACY) -> MoveIssue:
    return MoveIssue(
        move_number=(ply + 1) // 2,
        ply=ply,
        color="white",
        player_move="Ra8+",
        best_move="Ra2",
        eval_before_cp=before,
        eval_after_best_cp=before,
        eval_after_played_cp=after,
        centipawn_loss=abs(before - after),
        category=category,
    )


def test_queen_trades_count_only_when_real_choice_exists():
    trade = _game(
        1,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qxe2+ *',
    )
    avoid = _game(
        2,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qf1 *',
    )

    model = build_behavior_model([trade, avoid])

    queen_trades = model.play_style.decision_tendencies.queen_trades
    assert queen_trades.opportunities == 2
    assert queen_trades.choices_matching_tendency == 1
    assert queen_trades.rate == 0.5


def test_behavior_model_from_stored_game_signals_matches_full_scan():
    games = [
        _game(
            21,
            '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qxe2+ *',
        ),
        _game(
            22,
            '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/R6K w - - 0 1"]\n\n1. Ra8+ *',
            issues=[_issue(1, -300, -280)],
        ),
    ]

    old_model = build_behavior_model(games)
    saved_signals = [
        behavior_signals_from_json(behavior_signals_to_json(scan_game(game)))
        for game in games
    ]
    new_model = build_behavior_model_from_signals(games, saved_signals)

    assert new_model.model_dump() == old_model.model_dump()


def test_forced_recaptures_do_not_count_as_simplification_choices():
    game = _game(
        3,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/4r3/8/R3R2K b - - 0 1"]\n\n1... Rxe1+ 2. Rxe1+ *',
    )

    signals = scan_game(game)

    assert signals.style_counts[("simplification", "opportunities")] == 0


def test_behavior_changes_by_game_state_when_player_is_behind():
    active = _game(
        4,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/R6K w - - 0 1"]\n\n1. Ra8+ *',
        issues=[_issue(1, -300, -280)],
    )
    passive = _game(
        5,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/R6K w - - 0 1"]\n\n1. Ra2 *',
        issues=[_issue(1, -300, -300)],
    )

    model = build_behavior_model([active, passive])

    behind = model.play_style.game_state_behavior.behind
    assert behind.counterplay_opportunities == 2
    assert behind.counterplay_rate == 0.5
    assert behind.counterplay_choices == 1
    assert model.play_style.decision_tendencies.counterplay.opportunities == 2


def test_blunders_are_not_automatically_risk_taking_style():
    blunder = _game(
        6,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qf1 *',
        issues=[_issue(1, 0, -900, MistakeCategory.BLUNDER)],
    )

    model = build_behavior_model([blunder])

    assert model.play_style.core_dimensions.risk_taking.score == 0.0
    assert model.decision_profile.risk_taking_style != "aggressive"


def test_low_sample_style_data_keeps_low_confidence():
    game = _game(
        7,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qxe2+ *',
    )

    model = build_behavior_model([game])

    assert model.play_style.decision_tendencies.queen_trades.opportunities == 1
    assert model.play_style.decision_tendencies.queen_trades.confidence < 0.4


def test_initiative_and_tactical_preference_can_differ():
    initiative_only = _game(
        8,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/R6K w - - 0 1"]\n\n1. Ra8+ *',
    )
    tactical_only = _game(
        9,
        '[SetUp "1"]\n[FEN "k7/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qxe2 *',
    )

    model = build_behavior_model([initiative_only, tactical_only])

    core = model.play_style.core_dimensions
    assert core.initiative_seeking.score != core.tactical_preference.score
    assert model.play_style.decision_tendencies.forcing_moves.opportunities >= 2
    assert model.play_style.decision_tendencies.queen_trades.choices_matching_tendency == 1


def test_game_state_metrics_use_their_own_denominators():
    trade = _game(
        10,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qxe2+ *',
        issues=[_issue(1, 300, 310)],
    )
    check = _game(
        11,
        '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/R6K w - - 0 1"]\n\n1. Ra8+ *',
        issues=[_issue(1, 300, 310)],
    )

    ahead = build_behavior_model([trade, check]).play_style.game_state_behavior.ahead

    assert ahead.queen_trade_opportunities == 1
    assert ahead.forcing_move_opportunities == 2
    assert ahead.risk_opportunities != ahead.forcing_move_opportunities


def test_style_summary_changes_with_supported_behavior():
    initiative_games = [
        _game(
            index,
            '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/R6K w - - 0 1"]\n\n1. Ra8+ *',
        )
        for index in range(12, 18)
    ]
    quiet_games = [
        _game(
            index,
            '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/R6K w - - 0 1"]\n\n1. Ra2 *',
        )
        for index in range(18, 24)
    ]

    active_summary = build_behavior_model(initiative_games).play_style.style_summary
    quiet_summary = build_behavior_model(quiet_games).play_style.style_summary

    assert active_summary != quiet_summary
    assert "initiative" in active_summary.lower() or "forcing" in active_summary.lower()
