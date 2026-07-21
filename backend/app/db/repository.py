from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from app.db.database import connect, row_to_dict
from app.db import supabase_store
from app.models.schemas import (
    AnalysisResponse,
    GameSummary,
    MoveHighlight,
    MoveIssue,
    PlayerColor,
    TacticalEvent,
)


@dataclass
class StoredGame:
    id: int
    public_id: str
    user_id: str
    pgn_text: str
    player_color: str
    summary: GameSummary
    issues: list[MoveIssue]
    highlights: list[MoveHighlight]
    tactical_events: list[TacticalEvent]
    created_at: str
    behavior_signals: dict | None = None


@dataclass(frozen=True)
class SavedGameReference:
    id: int
    public_id: str


def save_game(
    user_id: str,
    pgn_text: str,
    player_color: PlayerColor,
    analysis: AnalysisResponse,
) -> SavedGameReference:
    public_id = uuid4().hex
    summary_payload = analysis.summary.model_dump()
    issues_payload = [issue.model_dump() for issue in analysis.issues]
    highlights_payload = [highlight.model_dump() for highlight in analysis.highlights]
    tactical_events_payload = [event.model_dump() for event in analysis.tactical_events]
    created_at = datetime.now(timezone.utc).isoformat()

    if supabase_store.is_enabled():
        row = supabase_store.insert(
            "stored_games",
            {
                "public_id": public_id,
                "user_id": user_id.strip(),
                "pgn_text": pgn_text,
                "player_color": player_color.value,
                "summary_json": summary_payload,
                "issues_json": issues_payload,
                "highlights_json": highlights_payload,
                "tactical_events_json": tactical_events_payload,
                "behavior_signals_json": None,
                "created_at": created_at,
            },
        )
        return SavedGameReference(id=int(row["id"]), public_id=str(row["public_id"]))

    summary_json = json.dumps(summary_payload)
    issues_json = json.dumps(issues_payload)
    highlights_json = json.dumps(highlights_payload)
    tactical_events_json = json.dumps(tactical_events_payload)

    with connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO stored_games (public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, behavior_signals_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                public_id,
                user_id.strip(),
                pgn_text,
                player_color.value,
                summary_json,
                issues_json,
                highlights_json,
                tactical_events_json,
                None,
                created_at,
            ),
        )
        conn.commit()
        return SavedGameReference(id=int(cursor.lastrowid), public_id=public_id)


def list_games_for_user(user_id: str) -> list[StoredGame]:
    if supabase_store.is_enabled():
        rows = supabase_store.select(
            "stored_games",
            f"select=*&{supabase_store.eq_filter('user_id', user_id.strip())}&order=created_at.asc",
        )
        return _rows_to_stored_games(rows)

    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, behavior_signals_json, created_at
            FROM stored_games
            WHERE user_id = ?
            ORDER BY created_at ASC
            """,
            (user_id.strip(),),
        ).fetchall()

    return _rows_to_stored_games(rows)


def list_all_games_for_user(user_id: str) -> list[StoredGame]:
    if supabase_store.is_enabled():
        rows = supabase_store.select(
            "stored_games",
            f"select=*&{supabase_store.eq_filter('user_id', user_id.strip())}&order=created_at.desc,id.desc",
        )
        return _rows_to_stored_games(rows)

    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, behavior_signals_json, created_at
            FROM stored_games
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (user_id.strip(),),
        ).fetchall()

    return _rows_to_stored_games(rows)


def list_recent_games_for_user(user_id: str, limit: int = 5) -> list[StoredGame]:
    if supabase_store.is_enabled():
        rows = supabase_store.select(
            "stored_games",
            f"select=*&{supabase_store.eq_filter('user_id', user_id.strip())}&order=created_at.desc&limit={limit}",
        )
        return _rows_to_stored_games(rows)

    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, behavior_signals_json, created_at
            FROM stored_games
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id.strip(), limit),
        ).fetchall()
    return _rows_to_stored_games(rows)


def get_game_for_user(game_id: str, user_id: str) -> StoredGame | None:
    if supabase_store.is_enabled():
        rows = supabase_store.select(
            "stored_games",
            (
                "select=*&"
                f"{supabase_store.eq_filter('public_id', game_id)}&"
                f"{supabase_store.eq_filter('user_id', user_id.strip())}&"
                "limit=1"
            ),
        )
        return _rows_to_stored_games(rows)[0] if rows else None

    with connect() as conn:
        row = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, behavior_signals_json, created_at
            FROM stored_games
            WHERE public_id = ? AND user_id = ?
            """,
            (game_id, user_id.strip()),
        ).fetchone()
    if row is None:
        return None
    return _rows_to_stored_games([row])[0]


def delete_game_for_user(game_id: str, user_id: str) -> bool:
    if supabase_store.is_enabled():
        return supabase_store.delete(
            "stored_games",
            (
                f"{supabase_store.eq_filter('public_id', game_id)}&"
                f"{supabase_store.eq_filter('user_id', user_id.strip())}"
            ),
        )

    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM stored_games WHERE public_id = ? AND user_id = ?",
            (game_id, user_id.strip()),
        )
        conn.commit()
        return cursor.rowcount > 0


def update_game_summary(game_id: int, user_id: str, summary: GameSummary) -> None:
    if supabase_store.is_enabled():
        supabase_store.update(
            "stored_games",
            f"id=eq.{game_id}&{supabase_store.eq_filter('user_id', user_id.strip())}",
            {"summary_json": summary.model_dump()},
        )
        return

    with connect() as conn:
        conn.execute(
            """
            UPDATE stored_games
            SET summary_json = ?
            WHERE id = ? AND user_id = ?
            """,
            (summary.model_dump_json(), game_id, user_id.strip()),
        )
        conn.commit()


def _rows_to_stored_games(rows: list) -> list[StoredGame]:
    games: list[StoredGame] = []
    for row in rows:
        data = row if isinstance(row, dict) else row_to_dict(row)
        summary_raw = data["summary_json"]
        summary = (
            GameSummary.model_validate(summary_raw)
            if isinstance(summary_raw, dict)
            else GameSummary.model_validate_json(summary_raw)
        )
        issues_raw = _json_value(data["issues_json"], [])
        issues = [MoveIssue.model_validate(item) for item in issues_raw]
        highlights_raw = _json_value(data.get("highlights_json"), [])
        highlights = [
            MoveHighlight.model_validate(item) for item in highlights_raw
        ]
        tactical_events_raw = _json_value(data.get("tactical_events_json"), [])
        tactical_events = [
            TacticalEvent.model_validate(item) for item in tactical_events_raw
        ]
        if not tactical_events:
            tactical_events = [
                event
                for issue in issues
                for event in issue.tactical_events
            ]
        behavior_signals = _json_value(data.get("behavior_signals_json"), None)
        games.append(
            StoredGame(
                id=data["id"],
                public_id=data["public_id"],
                user_id=data["user_id"],
                pgn_text=data["pgn_text"],
                player_color=data["player_color"],
                summary=summary,
                issues=issues,
                highlights=highlights,
                tactical_events=tactical_events,
                created_at=data["created_at"],
                behavior_signals=behavior_signals,
            )
        )
    return games


def count_games_for_user(user_id: str) -> int:
    if supabase_store.is_enabled():
        rows = supabase_store.select(
            "stored_games",
            f"select=id&{supabase_store.eq_filter('user_id', user_id.strip())}",
        )
        return len(rows)

    with connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS count FROM stored_games WHERE user_id = ?",
            (user_id.strip(),),
        ).fetchone()
    return int(row["count"]) if row else 0


def latest_game_for_user(user_id: str) -> StoredGame | None:
    if supabase_store.is_enabled():
        rows = supabase_store.select(
            "stored_games",
            f"select=*&{supabase_store.eq_filter('user_id', user_id.strip())}&order=created_at.desc,id.desc&limit=1",
        )
        return _rows_to_stored_games(rows)[0] if rows else None

    with connect() as conn:
        row = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, behavior_signals_json, created_at
            FROM stored_games
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            (user_id.strip(),),
        ).fetchone()
    if row is None:
        return None
    return _rows_to_stored_games([row])[0]


def save_game_behavior_signals(game_id: int, user_id: str, behavior_signals: dict) -> None:
    if supabase_store.is_enabled():
        supabase_store.update(
            "stored_games",
            f"id=eq.{game_id}&{supabase_store.eq_filter('user_id', user_id.strip())}",
            {"behavior_signals_json": behavior_signals},
        )
        return

    with connect() as conn:
        conn.execute(
            """
            UPDATE stored_games
            SET behavior_signals_json = ?
            WHERE id = ? AND user_id = ?
            """,
            (json.dumps(behavior_signals), game_id, user_id.strip()),
        )
        conn.commit()


def _json_value(value, default):
    if value is None:
        return default
    if isinstance(value, str):
        return json.loads(value)
    return value
