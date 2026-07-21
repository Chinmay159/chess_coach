from __future__ import annotations

import contextlib
import contextvars
import logging
import os
import time
from collections import defaultdict
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

logger = logging.getLogger("app.perf")

_request_id = contextvars.ContextVar("perf_request_id", default="-")
_stats = contextvars.ContextVar("perf_stats", default=None)


def perf_enabled() -> bool:
    return os.getenv("PERF_LOGS", "").strip().lower() in {"1", "true", "yes", "on"}


def _format_fields(fields: dict[str, Any]) -> str:
    return " ".join(f"{key}={value}" for key, value in fields.items() if value is not None)


@contextlib.contextmanager
def perf_context(prefix: str) -> Iterator[str]:
    request_id = f"{prefix}-{uuid4().hex[:8]}"
    id_token = _request_id.set(request_id)
    stats_token = _stats.set(defaultdict(list))
    try:
        yield request_id
    finally:
        _stats.reset(stats_token)
        _request_id.reset(id_token)


@contextlib.contextmanager
def perf_span(name: str, **fields: Any) -> Iterator[None]:
    if not perf_enabled():
        yield
        return

    started_at = time.perf_counter()
    try:
        yield
    finally:
        duration_ms = (time.perf_counter() - started_at) * 1000
        field_text = _format_fields(fields)
        logger.info(
            "[PERF] %s request_id=%s duration_ms=%.1f%s%s",
            name,
            _request_id.get(),
            duration_ms,
            " " if field_text else "",
            field_text,
        )


def perf_event(name: str, **fields: Any) -> None:
    if not perf_enabled():
        return
    field_text = _format_fields(fields)
    logger.info(
        "[PERF] %s request_id=%s%s%s",
        name,
        _request_id.get(),
        " " if field_text else "",
        field_text,
    )


def record_perf_stat(key: str, duration_ms: float) -> None:
    if not perf_enabled():
        return
    stats = _stats.get()
    if stats is not None:
        stats[key].append(duration_ms)


def perf_stat_summary(name: str, key: str, **fields: Any) -> None:
    if not perf_enabled():
        return
    stats = _stats.get()
    values = list(stats.get(key, [])) if stats is not None else []
    if not values:
        perf_event(name, count=0, **fields)
        return
    total_ms = sum(values)
    perf_event(
        name,
        count=len(values),
        total_ms=f"{total_ms:.1f}",
        avg_ms=f"{total_ms / len(values):.1f}",
        max_ms=f"{max(values):.1f}",
        **fields,
    )
