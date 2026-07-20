from app.db.repository import StoredGame
from app.models.schemas import (
    GameSummary,
    TacticalConsequence,
    TacticalEvent,
    TacticalEvidence,
    TacticalRelevance,
)
from app.services.player_insights import build_player_insights


def _event(motif: str, interaction: str, ply: int = 1) -> TacticalEvent:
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
            material_swing_cp=400,
            evaluation_swing_cp=300,
            wins_piece=True,
        ),
        evidence=TacticalEvidence(best_move="Nc7+"),
        relevance=TacticalRelevance(
            confidence=0.9,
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


def test_strength_requires_positive_found_evidence():
    games = [_game(index, [], f"2026-07-{index:02d}") for index in range(1, 7)]

    strengths, weaknesses = build_player_insights(games)

    assert strengths == []
    assert weaknesses == []


def test_insights_distinguish_found_from_missed_and_allowed():
    games = [
        _game(1, [_event("pin", "found")], "2026-07-01"),
        _game(2, [_event("pin", "found")], "2026-07-02"),
        _game(3, [_event("pin", "found")], "2026-07-03"),
        _game(4, [_event("fork", "missed")], "2026-07-04"),
        _game(5, [_event("fork", "allowed")], "2026-07-05"),
    ]

    strengths, weaknesses = build_player_insights(games)

    assert strengths[0].kind == "strength"
    assert strengths[0].key == "pin_found"
    assert "found 3" in strengths[0].evidence
    assert weaknesses[0].kind == "weakness"
    assert weaknesses[0].key == "fork_negative"
    assert "missed 1 and allowed 1" in weaknesses[0].evidence
    assert weaknesses[0].category == "defensive"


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

    _strengths, weaknesses = build_player_insights(games)

    overload = next(insight for insight in weaknesses if insight.key == "overload_negative")
    assert overload.trend in {"worsening", "newly_emerging"}
    assert overload.evidence_details.recent_count > overload.evidence_details.earlier_count
