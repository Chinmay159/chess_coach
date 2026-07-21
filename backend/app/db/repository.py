from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from app.db.database import connect, row_to_dict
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


def save_game(
    user_id: str,
    pgn_text: str,
    player_color: PlayerColor,
    analysis: AnalysisResponse,
) -> int:
    public_id = uuid4().hex
    summary_json = analysis.summary.model_dump_json()
    issues_json = json.dumps([issue.model_dump() for issue in analysis.issues])
    highlights_json = json.dumps(
        [highlight.model_dump() for highlight in analysis.highlights]
    )
    tactical_events_json = json.dumps(
        [event.model_dump() for event in analysis.tactical_events]
    )

    with connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO stored_games (public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def list_games_for_user(user_id: str) -> list[StoredGame]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, created_at
            FROM stored_games
            WHERE user_id = ?
            ORDER BY created_at ASC
            """,
            (user_id.strip(),),
        ).fetchall()

    return _rows_to_stored_games(rows)


def list_all_games_for_user(user_id: str) -> list[StoredGame]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, created_at
            FROM stored_games
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (user_id.strip(),),
        ).fetchall()

    return _rows_to_stored_games(rows)


def list_recent_games_for_user(user_id: str, limit: int = 5) -> list[StoredGame]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, created_at
            FROM stored_games
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id.strip(), limit),
        ).fetchall()
    return _rows_to_stored_games(rows)


def get_game_for_user(game_id: str, user_id: str) -> StoredGame | None:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, created_at
            FROM stored_games
            WHERE public_id = ? AND user_id = ?
            """,
            (game_id, user_id.strip()),
        ).fetchone()
    if row is None:
        return None
    return _rows_to_stored_games([row])[0]


def delete_game_for_user(game_id: str, user_id: str) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM stored_games WHERE public_id = ? AND user_id = ?",
            (game_id, user_id.strip()),
        )
        conn.commit()
        return cursor.rowcount > 0


def update_game_summary(game_id: int, user_id: str, summary: GameSummary) -> None:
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
        data = row_to_dict(row)
        summary = GameSummary.model_validate_json(data["summary_json"])
        issues_raw = json.loads(data["issues_json"])
        issues = [MoveIssue.model_validate(item) for item in issues_raw]
        highlights_raw = json.loads(data.get("highlights_json") or "[]")
        highlights = [
            MoveHighlight.model_validate(item) for item in highlights_raw
        ]
        tactical_events_raw = json.loads(data.get("tactical_events_json") or "[]")
        tactical_events = [
            TacticalEvent.model_validate(item) for item in tactical_events_raw
        ]
        if not tactical_events:
            tactical_events = [
                event
                for issue in issues
                for event in issue.tactical_events
            ]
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
            )
        )
    return games


def count_games_for_user(user_id: str) -> int:
    with connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS count FROM stored_games WHERE user_id = ?",
            (user_id.strip(),),
        ).fetchone()
    return int(row["count"]) if row else 0


def latest_game_for_user(user_id: str) -> StoredGame | None:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json, highlights_json, tactical_events_json, created_at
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
