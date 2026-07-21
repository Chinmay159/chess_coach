from __future__ import annotations

import pytest

from app.api.routes import behavior as behavior_route
from app.db.repository import StoredGame
from app.models.schemas import GameSummary
from app.services.behavior_scanner import behavior_signals_to_json, scan_game


def _game(game_id: int, pgn: str, behavior_signals: dict | None = None) -> StoredGame:
    return StoredGame(
        id=game_id,
        public_id=f"game-{game_id}",
        user_id="user",
        pgn_text=pgn,
        player_color="white",
        summary=GameSummary(white="You", black="Them", result="*", total_moves=1),
        issues=[],
        highlights=[],
        tactical_events=[],
        created_at=f"2026-07-{game_id:02d}T00:00:00+00:00",
        behavior_signals=behavior_signals,
    )


@pytest.mark.anyio
async def test_behavior_analyze_scans_only_missing_game_signals(monkeypatch):
    stored_signal = behavior_signals_to_json(
        scan_game(
            _game(
                1,
                '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qxe2+ *',
            )
        )
    )
    games = [
        _game(
            1,
            '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4q3/4Q2K w - - 0 1"]\n\n1. Qxe2+ *',
            stored_signal,
        ),
        _game(
            2,
            '[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/8/R6K w - - 0 1"]\n\n1. Ra8+ *',
        ),
    ]
    scanned_ids = []
    saved_ids = []

    def fake_scan_game(game):
        scanned_ids.append(game.id)
        return scan_game(game)

    monkeypatch.setattr(behavior_route, "list_games_for_user", lambda user_id: games)
    monkeypatch.setattr(behavior_route, "get_cached_behavior", lambda user_id, fingerprint: None)
    monkeypatch.setattr(behavior_route, "save_behavior_cache", lambda user_id, fingerprint, model: None)
    monkeypatch.setattr(behavior_route, "scan_game", fake_scan_game)
    monkeypatch.setattr(
        behavior_route,
        "save_game_behavior_signals",
        lambda game_id, user_id, signals: saved_ids.append(game_id),
    )

    model = await behavior_route.analyze_behavior(user_id="user")

    assert model.total_games == 2
    assert scanned_ids == [2]
    assert saved_ids == [2]
