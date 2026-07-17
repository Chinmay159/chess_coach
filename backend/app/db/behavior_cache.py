from __future__ import annotations

from datetime import datetime, timezone
import json

from app.db.database import connect, row_to_dict
from app.db.repository import StoredGame
from app.models.behavior_schemas import BehaviorModel


def games_fingerprint(games: list[StoredGame]) -> str:
    if not games:
        return "0"
    ids = ",".join(str(game.id) for game in sorted(games, key=lambda g: g.id))
    latest = max(games, key=lambda g: g.created_at).created_at
    return f"{len(games)}:{ids}:{latest}"


def get_cached_behavior(user_id: str, fingerprint: str) -> BehaviorModel | None:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT games_fingerprint, result_json
            FROM behavior_cache
            WHERE user_id = ?
            """,
            (user_id.strip(),),
        ).fetchone()
    if row is None:
        return None
    data = row_to_dict(row)
    if data["games_fingerprint"] != fingerprint:
        return None
    payload = json.loads(data["result_json"])
    tactical = payload.setdefault("tactical_patterns", {})
    tactical.setdefault("missed_mate_opportunities", 0.0)
    return BehaviorModel.model_validate(payload)


def save_behavior_cache(
    user_id: str,
    fingerprint: str,
    model: BehaviorModel,
) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO behavior_cache (user_id, games_fingerprint, result_json, computed_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                games_fingerprint = excluded.games_fingerprint,
                result_json = excluded.result_json,
                computed_at = excluded.computed_at
            """,
            (
                user_id.strip(),
                fingerprint,
                model.model_dump_json(),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
