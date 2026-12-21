"""Decision gate runtime service: dual-protocol (System One / Chat JSON), 4.0s timeout, Fail-Open."""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, TypeVar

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
    read_disabled_feature_domains,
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
    DecisionConfigResponse,
    DeskScheduleVerdict,
    ForgetConsentVerdict,
    TurnDecision,
)
from app.decision.systemone_adapter import (
    run_desk_schedule_systemone,
    run_forget_consent_systemone,
    run_turn_routing_systemone,
)
from app.llm.base import LLMConfigurationError
from app.llm.decision_client import (
    DecisionClientError,
    is_chat_completions_unsupported_error,
)
from app.llm.factory import (
    get_llm_client_for_role,
    has_role_client_override,
    is_role_configured,
)
from app.llm.roles import resolve_role_endpoint

logger = logging.getLogger("decision.service")
GateName = Literal["turn_router", "forget_gate", "schedule_guard"]
T = TypeVar("T")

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


async def _call_chat_json(
    db: aiosqlite.Connection,
    messages: list[dict[str, Any]],
    *,
    timeout_sec: float = DECISION_TIMEOUT_SEC,
) -> tuple[str | None, int, bool]:
    """Invoke Chat JSON decision client; returns (raw_text, latency_ms, unsupported_chat_err)."""
    if not await is_role_configured(db, "decision"):
        return None, 0, False
    started = time.perf_counter()
    try:
        client = await get_llm_client_for_role(db, "decision")
        call_kwargs: dict[str, Any] = {"messages": messages, "tools": None, "temperature": 0.1}
        params = inspect.signature(client.chat).parameters
        if "max_tokens" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            call_kwargs["max_tokens"] = 384
        resp = await asyncio.wait_for(client.chat(**call_kwargs), timeout=timeout_sec)
        return (resp.content or "").strip() or None, int((time.perf_counter() - started) * 1000), False
    except (TimeoutError, LLMConfigurationError, Exception) as exc:  # noqa: BLE001 — strict Fail-Open
        ms = int((time.perf_counter() - started) * 1000)
        logger.warning("Decision chat_json call failed (%dms), Fail-Open: %s", ms, exc)
        return None, ms, is_chat_completions_unsupported_error(exc)


async def _run_dual_protocol(
    db: aiosqlite.Connection,
    *,
    gate: GateName,
    cfg: DecisionConfigResponse,
    systemone_fn: Callable[[Any], Awaitable[T]],
    chat_messages: list[dict[str, Any]],
    chat_parser: Callable[[str, int], T],
) -> tuple[T | None, str, int]:
    """Execute a gate using System One or Chat JSON with automatic 404/400 fallback."""
    use_mock_chat = has_role_client_override("decision")

    async def _exec_sysone() -> T | None:
        started = time.perf_counter()
        try:
            ep = await resolve_role_endpoint(db, "decision")
            return await asyncio.wait_for(systemone_fn(ep), timeout=DECISION_TIMEOUT_SEC)
        except (TimeoutError, DecisionClientError, Exception) as exc:  # noqa: BLE001 — strict Fail-Open
            ms = int((time.perf_counter() - started) * 1000)
            logger.warning("Decision systemone %s failed (%dms), Fail-Open: %s", gate, ms, exc)
            record_trace(gate, ms, "[systemone] fail-open (timeout/error)", fallback=True)
            return None

    if not use_mock_chat and cfg.effective_protocol == "systemone":
        return await _exec_sysone(), "systemone", 0

    raw, ms, unsupported = await _call_chat_json(db, chat_messages, timeout_sec=DECISION_TIMEOUT_SEC)
    if raw is None and unsupported and not use_mock_chat and cfg.api_protocol == "auto":
        return await _exec_sysone(), "systemone", ms
    if raw is None:
        record_trace(gate, ms, "[chat_json] fail-open (timeout/error)", fallback=True)
        return None, "chat_json", ms
    try:
        return chat_parser(raw, ms), "chat_json", ms
    except DecisionParseError as exc:
        logger.warning("Decision %s parse error, Fail-Open: %s", gate, exc)
        record_trace(gate, ms, "[chat_json] fail-open (parse error)", fallback=True)
        return None, "chat_json", ms


async def decide_turn_routing(
    db: aiosqlite.Connection, user_text: str, recent_summary: str = "", active_locks_hint: str = "",
) -> TurnDecision:
    """Gate 1: route tool domains, auto-recall, and mood via System One or Chat JSON."""
    cfg = await get_decision_config(db)
    if not (cfg.role_configured and cfg.turn_router_enabled):
        return TurnDecision(used_fallback=True)
    disabled = await read_disabled_feature_domains(db)
    verdict, proto, ms = await _run_dual_protocol(
        db,
        gate="turn_router",
        cfg=cfg,
        systemone_fn=lambda ep: run_turn_routing_systemone(
            ep.base_url, ep.api_key, ep.model,
            user_text=user_text, recent_summary=recent_summary,
            active_locks_hint=active_locks_hint, disabled_domains=disabled, timeout=DECISION_TIMEOUT_SEC,
        ),
        chat_messages=build_turn_routing_messages(user_text, recent_summary, active_locks_hint),
        chat_parser=lambda raw, lat: parse_turn_decision(raw, latency_ms=lat),
    )
    if verdict is None or verdict.used_fallback:
        return TurnDecision(used_fallback=True, latency_ms=ms)
    if verdict.confidence < TURN_ROUTER_MIN_CONFIDENCE:
        record_trace("turn_router", verdict.latency_ms, f"[{proto}] fail-open (low conf={verdict.confidence:.2f})", fallback=True)
        return TurnDecision(used_fallback=True, confidence=verdict.confidence, latency_ms=verdict.latency_ms)
    dom_str = ",".join(verdict.tool_domains) if verdict.tool_domains else "none"
    record_trace("turn_router", verdict.latency_ms, f"[{proto}] domains=[{dom_str}] recall={verdict.needs_memory_recall} mood={verdict.user_mood_energy}", fallback=False)
    return verdict


async def decide_forget_consent(
    db: aiosqlite.Connection, user_message: str, scope_summary: str,
) -> ForgetConsentVerdict:
    """Gate 2: objectively judge unambiguous forget consent via System One or Chat JSON."""
    cfg = await get_decision_config(db)
    if not (cfg.role_configured and cfg.forget_gate_enabled):
        return ForgetConsentVerdict(used_fallback=True)
    verdict, proto, ms = await _run_dual_protocol(
        db,
        gate="forget_gate",
        cfg=cfg,
        systemone_fn=lambda ep: run_forget_consent_systemone(
            ep.base_url, ep.api_key, ep.model,
            user_message=user_message, scope_summary=scope_summary, timeout=DECISION_TIMEOUT_SEC,
        ),
        chat_messages=build_forget_consent_messages(user_message, scope_summary),
        chat_parser=lambda raw, lat: parse_forget_consent(raw, latency_ms=lat),
    )
    if verdict is None or verdict.used_fallback:
        return ForgetConsentVerdict(used_fallback=True, latency_ms=ms)
    record_trace("forget_gate", verdict.latency_ms, f"[{proto}] consent={verdict.is_unambiguous_consent} conf={verdict.confidence:.2f}", fallback=False)
    return verdict


async def decide_desk_schedule(
    db: aiosqlite.Connection, title: str, description: str = "",
) -> DeskScheduleVerdict:
    """Gate 3: classify unknown schedule desk-work compatibility via System One or Chat JSON."""
    cfg = await get_decision_config(db)
    if not (cfg.role_configured and cfg.schedule_guard_enabled):
        return DeskScheduleVerdict(used_fallback=True)
    verdict, proto, ms = await _run_dual_protocol(
        db,
        gate="schedule_guard",
        cfg=cfg,
        systemone_fn=lambda ep: run_desk_schedule_systemone(
            ep.base_url, ep.api_key, ep.model, title=title, description=description, timeout=DECISION_TIMEOUT_SEC,
        ),
        chat_messages=build_desk_schedule_messages(title, description),
        chat_parser=lambda raw, lat: parse_desk_schedule(raw, latency_ms=lat),
    )
    if verdict is None or verdict.used_fallback:
        return DeskScheduleVerdict(used_fallback=True, latency_ms=ms)
    record_trace("schedule_guard", verdict.latency_ms, f"[{proto}] desk={verdict.is_desk_work} conf={verdict.confidence:.2f}", fallback=False)
    return verdict


def bind_decision_events(
    bus: EventBus | None = None,
    db_factory: Callable[[], AbstractAsyncContextManager[aiosqlite.Connection]] | None = None,
) -> None:
    """Subscribe to ScheduleDeskVerdictRequestedEvent to warm up cache with negative failure cooldown."""
    target_bus = bus or event_bus
    factory = db_factory or get_db_connection

    async def _on_schedule_verdict_requested(event: ScheduleDeskVerdictRequestedEvent) -> None:
        key = normalize_schedule_key(event.schedule_id, event.title)
        if schedule_verdict_cache.get(event.schedule_id, event.title) is not None:
            return
        if schedule_verdict_cache.is_in_cooldown(event.schedule_id, event.title):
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
            elif verdict.used_fallback:
                schedule_verdict_cache.record_failure(event.schedule_id, event.title)
        finally:
            schedule_verdict_cache.clear_in_flight(key)

    target_bus.subscribe(ScheduleDeskVerdictRequestedEvent, _on_schedule_verdict_requested)
