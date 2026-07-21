from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

import requests

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.db import supabase_store  # noqa: E402


def _json_value(value: str) -> Any:
    return json.loads(value) if value else []


def _connect_sqlite(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _auth_user_ids() -> set[str]:
    response = requests.get(
        f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users",
        headers={
            "apikey": settings.supabase_service_role_key,
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
        },
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    users = payload.get("users", payload if isinstance(payload, list) else [])
    return {user["id"] for user in users}


def migrate(sqlite_path: Path) -> tuple[int, int]:
    if not supabase_store.is_enabled():
        raise RuntimeError(
            "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY before running the migration."
        )

    auth_user_ids = _auth_user_ids()
    copied_games = 0
    skipped_games = 0

    with _connect_sqlite(sqlite_path) as conn:
        games = conn.execute(
            """
            SELECT id, public_id, user_id, pgn_text, player_color, summary_json, issues_json,
                   highlights_json, tactical_events_json, created_at
            FROM stored_games
            ORDER BY id ASC
            """
        ).fetchall()
        for row in games:
            user_id = row["user_id"].strip()
            if user_id not in auth_user_ids:
                skipped_games += 1
                continue
            supabase_store.upsert(
                "stored_games",
                {
                    "public_id": row["public_id"],
                    "user_id": user_id,
                    "pgn_text": row["pgn_text"],
                    "player_color": row["player_color"],
                    "summary_json": _json_value(row["summary_json"]),
                    "issues_json": _json_value(row["issues_json"]),
                    "highlights_json": _json_value(row["highlights_json"]),
                    "tactical_events_json": _json_value(row["tactical_events_json"]),
                    "created_at": row["created_at"],
                },
                "public_id",
            )
            copied_games += 1
    return copied_games, skipped_games


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sqlite-path",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data/chess_coach.db",
    )
    args = parser.parse_args()
    copied_games, skipped_games = migrate(args.sqlite_path)
    print(
        f"Copied {copied_games} games. Skipped {skipped_games} legacy/demo games "
        "without matching Supabase Auth users. Behavior cache will recompute automatically."
    )


if __name__ == "__main__":
    main()
