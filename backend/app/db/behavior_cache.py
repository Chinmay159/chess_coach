from __future__ import annotations

from datetime import datetime, timezone
import json

from app.db import supabase_store
from app.db.database import connect, row_to_dict
from app.db.repository import StoredGame
from app.models.behavior_schemas import BehaviorModel

BEHAVIOR_CACHE_VERSION = "motif-games-v11-state-evidence"


def games_fingerprint(games: list[StoredGame]) -> str:
    if not games:
        return f"{BEHAVIOR_CACHE_VERSION}:0"
    ids = ",".join(str(game.id) for game in sorted(games, key=lambda g: g.id))
    latest = max(games, key=lambda g: g.created_at).created_at
    return f"{BEHAVIOR_CACHE_VERSION}:{len(games)}:{ids}:{latest}"


def get_cached_behavior(user_id: str, fingerprint: str) -> BehaviorModel | None:
    if supabase_store.is_enabled():
        rows = supabase_store.select(
            "behavior_cache",
            f"select=games_fingerprint,result_json&{supabase_store.eq_filter('user_id', user_id.strip())}&limit=1",
        )
        row = rows[0] if rows else None
    else:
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
    data = row if isinstance(row, dict) else row_to_dict(row)
    if data["games_fingerprint"] != fingerprint:
        return None
    payload = (
        data["result_json"]
        if isinstance(data["result_json"], dict)
        else json.loads(data["result_json"])
    )
    decision = payload.setdefault("decision_profile", {})
    decision.setdefault("forcing_move_rate", 0.0)
    payload.setdefault("tactical_motif_interaction_rates", {})
    tactical = payload.setdefault("tactical_patterns", {})
    tactical.setdefault("missed_mate_opportunities", 0.0)
    motif_rates = payload.setdefault("tactical_motif_rates", {})
    motif_rates.setdefault("checkmate", 0.0)
    motif_rates.setdefault("fork", 0.0)
    motif_rates.setdefault("pin", 0.0)
    motif_rates.setdefault("skewer", 0.0)
    motif_rates.setdefault("hanging_piece", 0.0)
    motif_rates.setdefault("back_rank_tactic", 0.0)
    motif_rates.setdefault("promotion_tactic", 0.0)
    motif_rates.setdefault("discovered_attack", 0.0)
    advanced_motif_rates = payload.setdefault("advanced_tactical_motif_rates", {})
    advanced_motif_rates.setdefault("removal_of_defender", 0.0)
    advanced_motif_rates.setdefault("interference", 0.0)
    advanced_motif_rates.setdefault("overload", 0.0)
    advanced_motif_rates.setdefault("sacrifice", 0.0)
    advanced_motif_rates.setdefault("double_check", 0.0)
    advanced_motif_rates.setdefault("trapped_piece", 0.0)
    for state in payload.setdefault("play_style", {}).setdefault("game_state_behavior", {}).values():
        if not isinstance(state, dict):
            continue
        for key in (
            "simplification",
            "forcing_move",
            "risk",
            "initiative",
            "tactical",
            "counterplay",
            "sacrifice",
            "queen_trade",
        ):
            state.setdefault(f"{key}_games_with_evidence", 0)
    return BehaviorModel.model_validate(payload)


def save_behavior_cache(
    user_id: str,
    fingerprint: str,
    model: BehaviorModel,
) -> None:
    if supabase_store.is_enabled():
        supabase_store.upsert(
            "behavior_cache",
            {
                "user_id": user_id.strip(),
                "games_fingerprint": fingerprint,
                "result_json": model.model_dump(),
                "computed_at": datetime.now(timezone.utc).isoformat(),
            },
            "user_id",
        )
        return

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
