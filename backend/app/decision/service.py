"""Decision gate runtime service: 4.0s timeout, Fail-Open fallback, and EventBus warmup."""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from app.core.database import get_db_connection
from app.core.events import EventBus, ScheduleDeskVerdictRequestedEvent, event_bus
from app.core.schedule_verdict_cache import (
    normalize_schedule_key,
    schedule_verdict_cache,
)
from app.decision.config import (
    clear_recent_traces,
    get_decision_config,
    get_recent_traces,
    record_trace,
    update_decision_config,
)
from app.decision.parser import (
    DecisionParseError,
    parse_desk_schedule,
    parse_forget_consent,
    parse_turn_decision,
)
from app.decision.prompts import (
    build_desk_schedule_messages,
    build_forget_consent_messages,
    build_turn_routing_messages,
)
from app.decision.schemas import (
    DeskScheduleVerdict,
    ForgetConsentVerdict,
    TurnDecision,
)
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role, is_role_configured

logger = logging.getLogger("decision.service")

DECISION_TIMEOUT_SEC = 4.0
TURN_ROUTER_MIN_CONFIDENCE = 0.60
FORGET_GATE_MIN_CONFIDENCE = 0.90
SCHEDULE_GUARD_MIN_CONFIDENCE = 0.70

__all__ = [
    "DECISION_TIMEOUT_SEC",
    "FORGET_GATE_MIN_CONFIDENCE",
    "SCHEDULE_GUARD_MIN_CONFIDENCE",
    "TURN_ROUTER_MIN_CONFIDENCE",
    "bind_decision_events",
    "clear_recent_traces",
    "decide_desk_schedule",
    "decide_forget_consent",
    "decide_turn_routing",
    "get_decision_config",
    "get_recent_traces",
    "update_decision_config",
]


async def _call_decision_json(
    db: aiosqlite.Connection,
    messages: list[dict[str, Any]],
    *,
    timeout_sec: float = DECISION_TIMEOUT_SEC,
) -> tuple[str | None, int]:
    """Invoke the optional decision role with strict timeout and signature-safe kwargs."""
    if not await is_role_configured(db, "decision"):
        return None, 0
    started = time.perf_counter()
    try:
        client = await get_llm_client_for_role(db, "decision")
        call_kwargs: dict[str, Any] = {"messages": messages, "tools": None, "temperature": 0.1}
        params = inspect.signature(client.chat).parameters
        if "max_tokens" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            call_kwargs["max_tokens"] = 384
        resp = await asyncio.wait_for(client.chat(**call_kwargs), timeout=timeout_sec)
        ms = int((time.perf_counter() - started) * 1000)
        return (resp.content or "").strip() or None, ms
    except (TimeoutError, LLMConfigurationError, Exception) as exc:  # noqa: BLE001 — strict Fail-Open
        ms = int((time.perf_counter() - started) * 1000)
        logger.warning("Decision gate call failed (%dms), falling back Fail-Open: %s", ms, exc)
        return None, ms


async def decide_turn_routing(
    db: aiosqlite.Connection,
    user_text: str,
    recent_summary: str = "",
    active_locks_hint: str = "",
) -> TurnDecision:
    """Gate 1: classify tool domains, memory recall need, mood energy, and file categories."""
    cfg = await get_decision_config(db)
    if not (cfg.role_configured and cfg.turn_router_enabled):
        return TurnDecision(used_fallback=True)
    msgs = build_turn_routing_messages(user_text, recent_summary, active_locks_hint)
    raw, ms = await _call_decision_json(db, msgs, timeout_sec=DECISION_TIMEOUT_SEC)
    if raw is None:
        record_trace("turn_router", ms, "fail-open (timeout/error)", fallback=True)
        return TurnDecision(used_fallback=True, latency_ms=ms)
    try:
        verdict = parse_turn_decision(raw, latency_ms=ms)
    except DecisionParseError as exc:
        logger.warning("Gate 1 parse error, Fail-Open: %s", exc)
        record_trace("turn_router", ms, "fail-open (parse error)", fallback=True)
        return TurnDecision(used_fallback=True, latency_ms=ms)
    if verdict.confidence < TURN_ROUTER_MIN_CONFIDENCE:
        record_trace("turn_router", ms, f"fail-open (low conf={verdict.confidence:.2f})", fallback=True)
        return TurnDecision(used_fallback=True, confidence=verdict.confidence, latency_ms=ms)
    dom_str = ",".join(verdict.tool_domains) if verdict.tool_domains else "none"
    record_trace("turn_router", ms, f"domains=[{dom_str}] recall={verdict.needs_memory_recall} mood={verdict.user_mood_energy}", fallback=False)
    return verdict


async def decide_forget_consent(
    db: aiosqlite.Connection,
    user_message: str,
    scope_summary: str,
) -> ForgetConsentVerdict:
    """Gate 2: objectively judge whether user_message is unambiguous consent to forget."""
    cfg = await get_decision_config(db)
    if not (cfg.role_configured and cfg.forget_gate_enabled):
        return ForgetConsentVerdict(used_fallback=True)
    msgs = build_forget_consent_messages(user_message, scope_summary)
    raw, ms = await _call_decision_json(db, msgs, timeout_sec=DECISION_TIMEOUT_SEC)
    if raw is None:
        record_trace("forget_gate", ms, "fail-open (timeout/error)", fallback=True)
        return ForgetConsentVerdict(used_fallback=True, latency_ms=ms)
    try:
        verdict = parse_forget_consent(raw, latency_ms=ms)
    except DecisionParseError as exc:
        logger.warning("Gate 2 parse error, Fail-Open: %s", exc)
        record_trace("forget_gate", ms, "fail-open (parse error)", fallback=True)
        return ForgetConsentVerdict(used_fallback=True, latency_ms=ms)
    record_trace("forget_gate", ms, f"consent={verdict.is_unambiguous_consent} conf={verdict.confidence:.2f}", fallback=False)
    return verdict


async def decide_desk_schedule(
    db: aiosqlite.Connection,
    title: str,
    description: str = "",
) -> DeskScheduleVerdict:
    """Gate 3: classify whether an unknown schedule title is desk-work compatible."""
    cfg = await get_decision_config(db)
    if not (cfg.role_configured and cfg.schedule_guard_enabled):
        return DeskScheduleVerdict(used_fallback=True)
    msgs = build_desk_schedule_messages(title, description)
    raw, ms = await _call_decision_json(db, msgs, timeout_sec=DECISION_TIMEOUT_SEC)
    if raw is None:
        record_trace("schedule_guard", ms, "fail-open (timeout/error)", fallback=True)
        return DeskScheduleVerdict(used_fallback=True, latency_ms=ms)
    try:
        verdict = parse_desk_schedule(raw, latency_ms=ms)
    except DecisionParseError as exc:
        logger.warning("Gate 3 parse error, Fail-Open: %s", exc)
        record_trace("schedule_guard", ms, "fail-open (parse error)", fallback=True)
        return DeskScheduleVerdict(used_fallback=True, latency_ms=ms)
    record_trace("schedule_guard", ms, f"desk={verdict.is_desk_work} conf={verdict.confidence:.2f}", fallback=False)
    return verdict


def bind_decision_events(
    bus: EventBus | None = None,
    db_factory: Callable[[], AbstractAsyncContextManager[aiosqlite.Connection]] | None = None,
) -> None:
    """Subscribe to ScheduleDeskVerdictRequestedEvent to warm up cache asynchronously."""
    target_bus = bus or event_bus
    factory = db_factory or get_db_connection

    async def _on_schedule_verdict_requested(event: ScheduleDeskVerdictRequestedEvent) -> None:
        key = normalize_schedule_key(event.schedule_id, event.title)
        if schedule_verdict_cache.get(event.schedule_id, event.title) is not None:
            return
        if not schedule_verdict_cache.mark_in_flight(key):
            return
        try:
            async with factory() as db:
                verdict = await decide_desk_schedule(db, event.title, event.description)
            if not verdict.used_fallback and verdict.confidence >= SCHEDULE_GUARD_MIN_CONFIDENCE:
                try:
                    exp_dt = datetime.fromisoformat(event.end_utc_iso)
                except ValueError:
                    exp_dt = datetime.now(UTC) + timedelta(minutes=60)
                schedule_verdict_cache.set(
                    event.schedule_id, event.title, verdict.is_desk_work, exp_dt, reason=verdict.reason
                )
        finally:
            schedule_verdict_cache.clear_in_flight(key)

    target_bus.subscribe(ScheduleDeskVerdictRequestedEvent, _on_schedule_verdict_requested)
