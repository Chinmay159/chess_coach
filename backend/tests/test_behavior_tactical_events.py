from app.db.repository import StoredGame
from app.models.schemas import (
    GameSummary,
    TacticalConsequence,
    TacticalEvent,
    TacticalEvidence,
    TacticalRelevance,
)
from app.services.behavior_scanner import aggregate_signals, scan_game


def test_behavior_scanner_counts_structured_found_events_without_issue():
    event = TacticalEvent(
        motif="fork",
        player_interaction="found",
        legacy_tag="fork",
        move="Nc7+",
        move_number=1,
        ply=1,
        color="white",
        position_before="8/8/8/8/8/8/8/8 w - - 0 1",
        position_after="8/8/8/8/8/8/8/8 b - - 1 1",
        consequence=TacticalConsequence(material_swing_cp=600, wins_piece=True),
        evidence=TacticalEvidence(best_move="Nc7+"),
        relevance=TacticalRelevance(
            confidence=0.9,
            importance=0.8,
            coaching_relevance=0.8,
            is_primary_idea=True,
        ),
        note="You found a meaningful fork.",
    )
    game = StoredGame(
        id=1,
        public_id="game",
        user_id="user",
        pgn_text='[White "You"]\n[Black "Them"]\n[Result "*"]\n\n1. e4 *',
        player_color="white",
        summary=GameSummary(white="You", black="Them", result="*", total_moves=1),
        issues=[],
        highlights=[],
        tactical_events=[event],
        created_at="2026-07-20T00:00:00+00:00",
    )

    signals = scan_game(game)
    aggregate = aggregate_signals([signals])

    assert signals.tactic_counts["fork"] == 1
    assert signals.tactic_interaction_counts[("fork", "found")] == 1
    assert aggregate.tactic_game_counts["fork"] == 1
