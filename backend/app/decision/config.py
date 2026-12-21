"""Decision gate configuration persistence and sanitized in-memory trace ring buffer."""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
from typing import Literal

import aiosqlite

from app.decision.schemas import (
    DecisionConfigResponse,
    DecisionConfigUpdate,
    DecisionTraceItem,
)
from app.llm.factory import is_role_configured
from app.llm.roles import resolve_role_endpoint

_SETTING_KEYS = (
    "decision_turn_router_enabled",
    "decision_forget_gate_enabled",
    "decision_schedule_guard_enabled",
)
_RECENT_TRACES: deque[DecisionTraceItem] = deque(maxlen=20)


def _parse_bool(raw: str | None, default: bool = True) -> bool:
    if raw is None or not str(raw).strip():
        return default
    return str(raw).strip().lower() not in ("0", "false", "no", "off")


def record_trace(
    gate: Literal["turn_router", "forget_gate", "schedule_guard"],
    latency_ms: int,
    summary: str,
    *,
    fallback: bool,
) -> None:
    """Append a sanitized decision trace entry into the 20-item ring buffer."""
    _RECENT_TRACES.appendleft(
        DecisionTraceItem(
            gate=gate,
            latency_ms=max(0, int(latency_ms)),
            summary=summary[:120],
            fallback=fallback,
            created_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    )


def get_recent_traces() -> list[DecisionTraceItem]:
    """Return up to 20 most recent sanitized decision diagnostic traces."""
    return list(_RECENT_TRACES)


def clear_recent_traces() -> None:
    """Clear in-memory diagnostic trace buffer (for test isolation)."""
    _RECENT_TRACES.clear()


async def get_decision_config(db: aiosqlite.Connection) -> DecisionConfigResponse:
    """Read decision role readiness and per-gate toggle switches from SQLite."""
    ph = ", ".join("?" for _ in _SETTING_KEYS)
    rows = await (await db.execute(f"SELECT key, value FROM app_settings WHERE key IN ({ph})", _SETTING_KEYS)).fetchall()
    s_map = {str(r["key"]): str(r["value"]) for r in rows}
    configured = await is_role_configured(db, "decision")
    ep = await resolve_role_endpoint(db, "decision")
    return DecisionConfigResponse(
        role_configured=configured,
        effective_model=ep.model if ep.configured else ("mock-decision" if configured else ""),
        turn_router_enabled=_parse_bool(s_map.get("decision_turn_router_enabled"), True),
        forget_gate_enabled=_parse_bool(s_map.get("decision_forget_gate_enabled"), True),
        schedule_guard_enabled=_parse_bool(s_map.get("decision_schedule_guard_enabled"), True),
    )


async def update_decision_config(
    db: aiosqlite.Connection,
    payload: DecisionConfigUpdate,
) -> DecisionConfigResponse:
    """Persist per-gate toggle switches into app_settings."""
    pairs = (
        ("decision_turn_router_enabled", payload.turn_router_enabled),
        ("decision_forget_gate_enabled", payload.forget_gate_enabled),
        ("decision_schedule_guard_enabled", payload.schedule_guard_enabled),
    )
    for key, val in pairs:
        if val is None:
            continue
        await db.execute(
            "INSERT INTO app_settings (key, value, is_secret, updated_at) VALUES (?, ?, 0, datetime('now')) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')",
            (key, "true" if val else "false"),
        )
    await db.commit()
    return await get_decision_config(db)
