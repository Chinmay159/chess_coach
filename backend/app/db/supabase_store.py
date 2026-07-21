from __future__ import annotations

from typing import Any
from urllib.parse import quote

import requests

from app.config import settings


class SupabaseStoreError(RuntimeError):
    pass


def is_enabled() -> bool:
    return settings.use_supabase_database


def _base_url() -> str:
    return f"{settings.supabase_url.rstrip('/')}/rest/v1"


def _headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": "application/json",
    }
    if extra:
        headers.update(extra)
    return headers


def _request(method: str, path: str, **kwargs: Any) -> Any:
    response = requests.request(
        method,
        f"{_base_url()}/{path}",
        headers=_headers(kwargs.pop("headers", None)),
        timeout=20,
        **kwargs,
    )
    if response.status_code >= 400:
        raise SupabaseStoreError(
            f"Supabase {method} {path} failed with {response.status_code}: {response.text}"
        )
    if not response.content:
        return None
    return response.json()


def _eq(value: str) -> str:
    return f"eq.{quote(value, safe='')}"


def select(table: str, query: str) -> list[dict[str, Any]]:
    return _request("GET", f"{table}?{query}") or []


def insert(table: str, payload: dict[str, Any]) -> dict[str, Any]:
    rows = _request(
        "POST",
        table,
        json=payload,
        headers={"Prefer": "return=representation"},
    )
    if not rows:
        raise SupabaseStoreError(f"Supabase insert into {table} returned no row")
    return rows[0]


def update(table: str, query: str, payload: dict[str, Any]) -> None:
    _request(
        "PATCH",
        f"{table}?{query}",
        json=payload,
        headers={"Prefer": "return=minimal"},
    )


def upsert(table: str, payload: dict[str, Any], conflict: str) -> None:
    _request(
        "POST",
        f"{table}?on_conflict={quote(conflict, safe=',')}",
        json=payload,
        headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
    )


def delete(table: str, query: str) -> bool:
    rows = _request(
        "DELETE",
        f"{table}?{query}",
        headers={"Prefer": "return=representation"},
    )
    return bool(rows)


def eq_filter(column: str, value: str) -> str:
    return f"{column}={_eq(value)}"
