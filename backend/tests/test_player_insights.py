from app.db.repository import StoredGame
from app.models.schemas import (
    GameSummary,
    MistakeCategory,
    MoveIssue,
    TacticalConsequence,
    TacticalEvent,
    TacticalEvidence,
    TacticalRelevance,
)
from app.services.profile_aggregator import build_player_profile
from app.services.player_insights import build_player_insights


def _event(
    motif: str,
    interaction: str,
    ply: int = 1,
    *,
    confidence: float = 0.9,
    material_swing_cp: int = 400,
    evaluation_swing_cp: int = 300,
) -> TacticalEvent:
    return TacticalEvent(
        motif=motif,
        player_interaction=interaction,
        legacy_tag=motif,
        move="Nc7+",
        move_number=(ply + 1) // 2,
        ply=ply,
        color="white",
        position_before="8/8/8/8/8/8/8/8 w - - 0 1",
        position_after="8/8/8/8/8/8/8/8 b - - 1 1",
        involved_squares=["c7", "a8", "e8"],
        involved_pieces=["N", "q", "r"],
        consequence=TacticalConsequence(
            material_swing_cp=material_swing_cp,
            evaluation_swing_cp=evaluation_swing_cp,
            wins_piece=True,
        ),
        evidence=TacticalEvidence(best_move="Nc7+"),
        relevance=TacticalRelevance(
            confidence=confidence,
            importance=0.8,
            coaching_relevance=0.8,
            is_primary_idea=True,
        ),
        note=f"{interaction} {motif}",
    )


def _game(game_id: int, events: list[TacticalEvent], date: str) -> StoredGame:
    return StoredGame(
        id=game_id,
        public_id=f"game-{game_id}",
        user_id="user",
        pgn_text='[White "You"]\n[Black "Them"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 *',
        player_color="white",
        summary=GameSummary(white="You", black="Them", result="*", total_moves=2),
        issues=[],
        highlights=[],
        tactical_events=events,
        created_at=f"{date}T00:00:00+00:00",
    )


def _winning_position_issue(ply: int = 20) -> MoveIssue:
    return MoveIssue(
        move_number=(ply + 1) // 2,
        ply=ply,
        color="white",
        player_move="Re1",
        best_move="Re1",
        eval_before_cp=220,
        eval_after_best_cp=240,
        eval_after_played_cp=230,
        centipawn_loss=10,
        category=MistakeCategory.INACCURACY,
    )


def _conversion_game(game_id: int, date: str) -> StoredGame:
    game = _game(game_id, [], date)
    game.summary.result = "1-0"
    game.issues = [_winning_position_issue()]
    return game


def _failed_conversion_game(game_id: int, date: str) -> StoredGame:
    game = _game(game_id, [], date)
    game.summary.result = "0-1"
    game.issues = [_winning_position_issue()]
    return game


def test_strength_requires_positive_found_evidence():
    games = [_game(index, [], f"2026-07-{index:02d}") for index in range(1, 7)]

    strengths, weaknesses, emerging = build_player_insights(games)

    assert strengths == []
    assert weaknesses == []
    assert emerging == []


def test_insights_distinguish_found_from_missed_and_allowed():
    games = [
        _game(1, [_event("pin", "found")], "2026-07-01"),
        _game(2, [_event("pin", "found")], "2026-07-02"),
        _game(3, [_event("pin", "found")], "2026-07-03"),
        _game(4, [_event("fork", "missed")], "2026-07-04"),
        _game(5, [_event("fork", "allowed")], "2026-07-05"),
    ]

    strengths, weaknesses, emerging = build_player_insights(games)

    assert strengths == []
    assert weaknesses == []
    assert any(insight.key == "pin_found" and insight.kind == "emerging" for insight in emerging)
    assert not any(insight.key == "fork_negative" for insight in emerging)


def test_insight_tracks_recent_trend_when_sample_is_large_enough():
    games = [
        _game(1, [], "2026-07-01"),
        _game(2, [], "2026-07-02"),
        _game(3, [_event("overload", "allowed")], "2026-07-03"),
        _game(4, [_event("overload", "allowed")], "2026-07-04"),
        _game(5, [_event("overload", "allowed")], "2026-07-05"),
        _game(6, [_event("overload", "allowed")], "2026-07-06"),
        _game(7, [_event("overload", "allowed")], "2026-07-07"),
        _game(8, [_event("overload", "allowed")], "2026-07-08"),
        _game(9, [_event("overload", "allowed")], "2026-07-09"),
        _game(10, [_event("overload", "allowed")], "2026-07-10"),
    ]

    _strengths, weaknesses, _emerging = build_player_insights(games)

    overload = next(insight for insight in weaknesses if insight.key == "overload_negative")
    assert overload.trend == "insufficient_data"
    assert overload.evidence_details.recent_count > overload.evidence_details.earlier_count


def test_established_strength_requires_stronger_recurring_evidence():
    games = [
        _game(index, [_event("skewer", "found")], f"2026-07-{index:02d}")
        for index in range(1, 5)
    ]

    strengths, weaknesses, emerging = build_player_insights(games)

    assert strengths == []
    assert weaknesses == []
    skewer = next(insight for insight in emerging if insight.key == "skewer_found")
    assert skewer.title == "Skewers"
    assert "skewer awareness" not in skewer.pattern.lower()


def test_strong_conversion_evidence_promotes_to_established_strength():
    games = [_conversion_game(index, f"2026-07-{index:02d}") for index in range(1, 9)]

    strengths, weaknesses, emerging = build_player_insights(games)

    assert weaknesses == []
    assert not any(insight.key == "conversion_strength" for insight in emerging)
    conversion = next(insight for insight in strengths if insight.key == "conversion_strength")
    assert conversion.kind == "strength"
    assert conversion.maturity == "established"
    assert conversion.evidence_details.count == 8


def test_profile_reports_winning_position_conversion_metric():
    games = [
        _conversion_game(1, "2026-07-01"),
        _conversion_game(2, "2026-07-02"),
        _failed_conversion_game(3, "2026-07-03"),
        _game(4, [], "2026-07-04"),
    ]

    profile = build_player_profile(games)

    assert profile.winning_position_conversion.eligible_games == 3
    assert profile.winning_position_conversion.converted_games == 2
    assert profile.winning_position_conversion.failed_games == 1
    assert profile.winning_position_conversion.rate == 0.6667


def test_profile_conversion_metric_has_no_rate_without_eligible_positions():
    profile = build_player_profile([_game(1, [], "2026-07-01")])

    assert profile.winning_position_conversion.eligible_games == 0
    assert profile.winning_position_conversion.rate is None


def test_single_failed_conversion_with_strong_rate_is_not_negative_insight():
    games = [
        *[_conversion_game(index, f"2026-07-{index:02d}") for index in range(1, 11)],
        _failed_conversion_game(11, "2026-07-11"),
    ]

    _strengths, weaknesses, emerging = build_player_insights(games)

    assert not any(insight.key == "conversion_failures" for insight in weaknesses)
    assert not any(insight.key == "conversion_failures" for insight in emerging)


def test_profile_uses_structured_insights_without_legacy_generic_fallbacks():
    games = [_game(index, [], f"2026-07-{index:02d}") for index in range(1, 7)]

    profile = build_player_profile(games)

    assert profile.strengths == []
    assert profile.weaknesses == []
    assert profile.strength_insights == []
    assert profile.weakness_insights == []
    assert profile.emerging_insights == []


def test_five_clean_found_tactics_promote_to_strength():
    games = [
        _game(index, [_event("discovered_attack", "found")], f"2026-07-{index:02d}")
        for index in range(1, 6)
    ]

    strengths, weaknesses, emerging = build_player_insights(games)

    assert weaknesses == []
    assert not any(insight.key == "discovered_attack_found" for insight in emerging)
    insight = next(item for item in strengths if item.key == "discovered_attack_found")
    assert insight.title == "Discovered Attacks"
    assert "consistently spot discovered attacks" in insight.pattern


def test_small_negative_sample_across_many_games_is_not_recurring_weakness():
    games = [
        _game(1, [_event("sacrifice", "missed")], "2026-07-01"),
        _game(2, [_event("sacrifice", "allowed")], "2026-07-02"),
        _game(3, [_event("sacrifice", "allowed")], "2026-07-03"),
        *[_game(index, [], f"2026-07-{index:02d}") for index in range(4, 19)],
    ]

    strengths, weaknesses, emerging = build_player_insights(games)

    assert strengths == []
    assert weaknesses == []
    concern = next(item for item in emerging if item.key == "sacrifice_negative")
    assert concern.kind == "emerging"
    assert "recurring" not in concern.pattern.lower()
    assert "allowing opponents" in concern.pattern


def test_one_missed_one_allowed_is_omitted():
    games = [
        _game(1, [_event("fork", "missed")], "2026-07-01"),
        _game(2, [_event("fork", "allowed")], "2026-07-02"),
        *[_game(index, [], f"2026-07-{index:02d}") for index in range(3, 19)],
    ]

    strengths, weaknesses, emerging = build_player_insights(games)

    assert strengths == []
    assert weaknesses == []
    assert not any(item.key == "fork_negative" for item in emerging)
