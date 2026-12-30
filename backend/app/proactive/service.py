"""Business logic for proactive rules CRUD, quiet hours, reminder personification, and Worker LLM execution."""

import logging
from datetime import datetime, time

import aiosqlite

from app.agent.open_loops import list_mature_open_loops, mark_open_loop_followed_up
from app.agent.persona import get_local_now, resolve_active_persona_id
from app.core.config import get_settings
from app.core.events import EventBus, ProactiveMessageEvent, event_bus
from app.core.schema_ddl_memory import DEFAULT_DESK_WHITELIST_KEYWORDS
from app.llm import factory as llm_factory
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_provider, get_llm_client_for_role
from app.proactive.context_guard import evaluate_desk_context_guard
from app.proactive.helpers import (
    GENTLE_FALLBACK_MESSAGE,
    PROACTIVE_LAST_LLM_ERROR_KEY,
    parse_hhmm,
    record_proactive_delivery,
    resolve_proactive_avatar_mood,
    row_to_proactive_rule,
    save_proactive_llm_error,
)
from app.proactive.prompt_builder import (
    REVIEW_RULE_TYPES,
    assemble_companion_prompt,
    parse_bool_setting,
)
from app.proactive.schemas import (
    ProactiveConfigResponse,
    ProactiveConfigUpdate,
    ProactiveRuleCreate,
    ProactiveRuleResponse,
    ProactiveRuleUpdate,
    ProactiveTriggerResponse,
)

logger = logging.getLogger("proactive.service")


def is_in_quiet_hours(now_local: datetime, quiet_start: str, quiet_end: str) -> bool:
    """Return True if now_local falls inside [quiet_start, quiet_end), supporting overnight spans."""
    start_t = parse_hhmm(quiet_start, time(23, 0))
    end_t = parse_hhmm(quiet_end, time(8, 0))
    if start_t == end_t:
        return False
    cur_t = time(now_local.hour, now_local.minute)
    if start_t < end_t:
        return start_t <= cur_t < end_t
    return cur_t >= start_t or cur_t < end_t


async def get_proactive_config(db: aiosqlite.Connection) -> ProactiveConfigResponse:
    """Load proactive companion settings from app_settings."""
    cur = await db.execute(
        """
        SELECT key, value FROM app_settings
        WHERE key IN (
            'proactive_enabled', 'feature_proactive_enabled', 'feature_reviews_enabled',
            'proactive_quiet_start', 'proactive_quiet_end', 'worker_provider_id',
            'role_worker_provider_id', 'proactive_desk_whitelist_keywords',
            'open_loop_opportunistic_care_enabled', 'proactive_last_llm_error'
        )
        """
    )
    cfg = {str(r["key"]): str(r["value"]) for r in await cur.fetchall()}
    feat_proactive = parse_bool_setting(cfg.get("feature_proactive_enabled"), True)
    proactive_on = parse_bool_setting(cfg.get("proactive_enabled"), True) and feat_proactive
    feat_reviews = parse_bool_setting(cfg.get("feature_reviews_enabled"), True)
    raw_worker = (
        cfg["role_worker_provider_id"] if "role_worker_provider_id" in cfg else (cfg.get("worker_provider_id") or "")
    ).strip()
    worker_id = int(raw_worker) if raw_worker.isdigit() else None
    desk_wl = cfg.get("proactive_desk_whitelist_keywords", DEFAULT_DESK_WHITELIST_KEYWORDS)
    open_loop_care_on = parse_bool_setting(cfg.get("open_loop_opportunistic_care_enabled"), True)
    last_err = (cfg.get(PROACTIVE_LAST_LLM_ERROR_KEY) or "").strip() or None

    return ProactiveConfigResponse(
        proactive_enabled=proactive_on,
        feature_proactive_enabled=feat_proactive,
        feature_reviews_enabled=feat_reviews,
        quiet_start=cfg.get("proactive_quiet_start") or "23:00",
        quiet_end=cfg.get("proactive_quiet_end") or "08:00",
        worker_provider_id=worker_id,
        desk_whitelist_keywords=desk_wl,
        open_loop_opportunistic_care_enabled=open_loop_care_on,
        last_llm_error=last_err,
    )


async def update_proactive_config(
    db: aiosqlite.Connection,
    payload: ProactiveConfigUpdate,
) -> ProactiveConfigResponse:
    """Persist global proactive companion settings into app_settings."""
    mapping: list[tuple[str, str]] = []
    if payload.proactive_enabled is not None:
        val = "true" if payload.proactive_enabled else "false"
        mapping.append(("proactive_enabled", val))
        mapping.append(("feature_proactive_enabled", val))
    if payload.quiet_start is not None:
        mapping.append(("proactive_quiet_start", payload.quiet_start))
    if payload.quiet_end is not None:
        mapping.append(("proactive_quiet_end", payload.quiet_end))
    if "worker_provider_id" in payload.model_fields_set:
        w_str = str(payload.worker_provider_id) if payload.worker_provider_id is not None else ""
        mapping.append(("worker_provider_id", w_str))
        mapping.append(("role_worker_provider_id", w_str))
    if payload.desk_whitelist_keywords is not None:
        mapping.append(("proactive_desk_whitelist_keywords", payload.desk_whitelist_keywords.strip()))
    if payload.open_loop_opportunistic_care_enabled is not None:
        mapping.append(
            ("open_loop_opportunistic_care_enabled", "true" if payload.open_loop_opportunistic_care_enabled else "false")
        )

    for k, v in mapping:
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret, updated_at)
            VALUES (?, ?, 0, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
            """,
            (k, v),
        )
    await db.commit()
    return await get_proactive_config(db)


async def list_proactive_rules(db: aiosqlite.Connection) -> list[ProactiveRuleResponse]:
    """List all proactive rules ordered by id."""
    cur = await db.execute("SELECT * FROM proactive_rules ORDER BY id ASC")
    rows = await cur.fetchall()
    return [row_to_proactive_rule(r) for r in rows]


async def get_proactive_rule(
    db: aiosqlite.Connection,
    rule_id: int,
) -> ProactiveRuleResponse | None:
    """Fetch a single proactive rule by ID."""
    cur = await db.execute("SELECT * FROM proactive_rules WHERE id = ?", (rule_id,))
    row = await cur.fetchone()
    return row_to_proactive_rule(row) if row else None


async def create_proactive_rule(
    db: aiosqlite.Connection,
    payload: ProactiveRuleCreate,
) -> ProactiveRuleResponse:
    """Insert a new proactive rule."""
    ins = await db.execute(
        """
        INSERT INTO proactive_rules (
            name, rule_type, trigger_type, interval_minutes, time_of_day, day_of_week,
            day_of_month, cron_expr, prompt_hint, enabled, desk_only, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
        """,
        (
            payload.name, payload.rule_type, payload.trigger_type, payload.interval_minutes,
            payload.time_of_day, payload.day_of_week, payload.day_of_month, payload.cron_expr,
            payload.prompt_hint.strip(), 1 if payload.enabled else 0, 1 if payload.desk_only else 0,
        ),
    )
    await db.commit()
    new_id = ins.lastrowid or 1
    rule = await get_proactive_rule(db, new_id)
    assert rule is not None
    return rule


async def update_proactive_rule(
    db: aiosqlite.Connection,
    rule_id: int,
    patch: ProactiveRuleUpdate,
) -> ProactiveRuleResponse | None:
    """Update fields of an existing proactive rule."""
    existing = await get_proactive_rule(db, rule_id)
    if not existing:
        return None
    updates = patch.model_dump(exclude_none=True)
    if not updates:
        return existing
    if "enabled" in updates:
        updates["enabled"] = 1 if updates["enabled"] else 0
    if "desk_only" in updates:
        updates["desk_only"] = 1 if updates["desk_only"] else 0
    updates["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    params = [*list(updates.values()), rule_id]
    await db.execute(f"UPDATE proactive_rules SET {set_clause} WHERE id = ?", params)
    await db.commit()
    return await get_proactive_rule(db, rule_id)


async def delete_proactive_rule(db: aiosqlite.Connection, rule_id: int) -> bool:
    """Delete a proactive rule by ID."""
    cur = await db.execute("DELETE FROM proactive_rules WHERE id = ?", (rule_id,))
    await db.commit()
    return cur.rowcount > 0


async def trigger_proactive_rule(
    db: aiosqlite.Connection,
    rule_id: int,
    *,
    force: bool = False,
    now_utc: datetime | None = None,
) -> ProactiveTriggerResponse | None:
    """Execute a proactive rule (checking quiet hours & toggles unless force=True)."""
    rule = await get_proactive_rule(db, rule_id)
    if not rule:
        return None
    cfg = await get_proactive_config(db)
    tz_row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone
    now_local, resolved_tz = get_local_now(tz_name, now_utc=now_utc)

    if not force:
        skip_map = (
            (not cfg.proactive_enabled or not cfg.feature_proactive_enabled, "Proactive companion module is disabled.", "proactive_disabled"),
            (rule.rule_type in REVIEW_RULE_TYPES and not cfg.feature_reviews_enabled, "Scheduled review module is disabled.", "reviews_disabled"),
            (is_in_quiet_hours(now_local, cfg.quiet_start, cfg.quiet_end), f"Within quiet hours ({cfg.quiet_start}–{cfg.quiet_end}).", "quiet_hours"),
        )
        for cond, msg, code in skip_map:
            if cond:
                return ProactiveTriggerResponse(
                    status="skipped", reason=msg, skipped_reason=code, rule_id=rule.id, rule_name=rule.name
                )
        if rule.desk_only:
            allowed, guard_reason = await evaluate_desk_context_guard(db, rule, now_utc=now_utc)
            if not allowed:
                skip_code = guard_reason or "desk_guard_blocked"
                return ProactiveTriggerResponse(
                    status="skipped", reason=skip_code, skipped_reason=skip_code, rule_id=rule.id, rule_name=rule.name
                )

    locked_pid = await resolve_active_persona_id(db)
    llm = (
        await get_llm_client_for_provider(db, cfg.worker_provider_id)
        if get_llm_client_for_provider is not llm_factory.get_llm_client_for_provider
        else await get_llm_client_for_role(db, "worker")
    )
    mature_loops = await list_mature_open_loops(db, now_utc=now_utc, limit=1)
    selected_loop = mature_loops[0] if mature_loops else None
    messages = await assemble_companion_prompt(
        db, rule, now_local, resolved_tz, persona_id=locked_pid, mature_open_loop=selected_loop
    )
    degraded = False
    try:
        resp = await llm.chat(messages=messages, tools=None, temperature=0.7)
        content = resp.content.strip()
        if not content:
            degraded = True
            err_msg = f"[{now_local.strftime('%m/%d %H:%M')}] {rule.name}: Worker LLM returned empty content."
            logger.warning("Proactive rule %s LLM returned empty content.", rule.id)
            await save_proactive_llm_error(db, err_msg)
            content = GENTLE_FALLBACK_MESSAGE
        else:
            await save_proactive_llm_error(db, "")
    except (LLMConfigurationError, Exception) as exc:  # noqa: BLE001 — degrade gracefully on any LLM failure
        degraded = True
        logger.warning("Proactive rule %s LLM failed: %s", rule.id, exc)
        err_summary = f"[{now_local.strftime('%m/%d %H:%M')}] {rule.name}: {str(exc).strip()[:180]}"
        await save_proactive_llm_error(db, err_summary)
        content = GENTLE_FALLBACK_MESSAGE

    avatar_mood = await resolve_proactive_avatar_mood(db, rule.name, content)
    notif_id, conv_id, msg_id = await record_proactive_delivery(
        db, rule, content, now_local, write_to_chat=not degraded,
        avatar_mood=avatar_mood, now_utc=now_utc, persona_id=locked_pid,
    )
    if selected_loop and not degraded:
        await mark_open_loop_followed_up(db, int(selected_loop["id"]), now_utc=now_utc)
    await event_bus.publish(
        ProactiveMessageEvent(
            rule_id=rule.id, rule_name=rule.name, conversation_id=conv_id,
            message_id=msg_id, notification_id=notif_id, content=content,
            avatar_mood=avatar_mood, chat_push=not degraded, persona_id=locked_pid,
        )
    )
    return ProactiveTriggerResponse(
        status="triggered", rule_id=rule.id, rule_name=rule.name,
        notification_id=notif_id, conversation_id=conv_id, message_id=msg_id, content=content,
    )


def bind_proactive_event_bus(bus: EventBus | None = None) -> None:
    """Subscribe proactive reminder handler to the central EventBus."""
    from app.proactive.reminders import bind_reminder_event_bus
    bind_reminder_event_bus(bus)
