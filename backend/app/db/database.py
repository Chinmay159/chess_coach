from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from app.config import settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS stored_games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT UNIQUE,
    user_id TEXT NOT NULL,
    pgn_text TEXT NOT NULL,
    player_color TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    issues_json TEXT NOT NULL,
    highlights_json TEXT NOT NULL DEFAULT '[]',
    tactical_events_json TEXT NOT NULL DEFAULT '[]',
    behavior_signals_json TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_stored_games_user_id ON stored_games(user_id);

CREATE TABLE IF NOT EXISTS behavior_cache (
    user_id TEXT PRIMARY KEY,
    games_fingerprint TEXT NOT NULL,
    result_json TEXT NOT NULL,
    computed_at TEXT NOT NULL
);
"""


def get_db_path() -> Path:
    path = Path(settings.database_path)
    if path.is_absolute():
        return path

    # Resolve relative paths from the backend package so the app uses the same
    # database file no matter where the process is launched from.
    backend_root = Path(__file__).resolve().parents[2]
    return backend_root / path


def connect() -> sqlite3.Connection:
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(_SCHEMA)
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(stored_games)").fetchall()
        }
        if "public_id" not in columns:
            conn.execute("ALTER TABLE stored_games ADD COLUMN public_id TEXT")
            conn.execute(
                "UPDATE stored_games SET public_id = lower(hex(randomblob(16))) WHERE public_id IS NULL"
            )
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_stored_games_public_id ON stored_games(public_id)"
            )
        else:
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_stored_games_public_id ON stored_games(public_id)"
            )
        if "highlights_json" not in columns:
            conn.execute(
                "ALTER TABLE stored_games ADD COLUMN highlights_json TEXT NOT NULL DEFAULT '[]'"
            )
        if "tactical_events_json" not in columns:
            conn.execute(
                "ALTER TABLE stored_games ADD COLUMN tactical_events_json TEXT NOT NULL DEFAULT '[]'"
            )
        if "behavior_signals_json" not in columns:
            conn.execute("ALTER TABLE stored_games ADD COLUMN behavior_signals_json TEXT")
        conn.commit()


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}
