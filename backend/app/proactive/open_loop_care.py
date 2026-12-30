"""Opportunistic natural care engine for mature open loops (zero-alarm window detection)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from app.agent.daily_rotation import append_proactive_message_to_daily_conversation
from app.agent.memory import format_l1_profile_markdown
from app.agent.open_loops import list_mature_open_loops, mark_open_loop_followed_up
from app.agent.persona import DEFAULT_PERSONA_MD, get_active_persona_row, get_local_now
from app.core.config import get_settings
from app.core.events import ProactiveMessageEvent, event_bus
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.notifications.service import create_notification
from app.presence.engine import presence_engine
from app.proactive.context_guard import evaluate_active_schedule_busy
from app.proactive.helpers import resolve_proactive_avatar_mood
from app.proactive.service import get_proactive_config, is_in_quiet_hours
from app.scheduler.pomodoro import pomodoro_manager

logger = logging.getLogger("proactive.open_loop_care")

OPPORTUNISTIC_LAST_AT_KEY = "open_loop_last_opportunistic_at"
OPPORTUNISTIC_COOLDOWN_HOURS = 18
RECENT_PROACTIVE_GAP_HOURS = 3
RECENT_CHAT_GAP_MINUTES = 45
RELAXED_IDLE_MIN_SEC = 25


def _utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _parse_utc(raw: str | None) -> datetime | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    try:
        dt = datetime.fromisoformat(cleaned)
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except ValueError:
        return None


async def _was_pomodoro_just_finished(db: aiosqlite.Connection, ref_utc: datetime) -> bool:
    row = await (
        await db.execute(
            "SELECT ended_at FROM pomodoro_sessions WHERE status = 'completed' "
            "AND ended_at IS NOT NULL ORDER BY id DESC LIMIT 1"
        )
    ).fetchone()
    ended_dt = _parse_utc(str(row["ended_at"])) if row else None
    return ended_dt is not None and 120 <= (ref_utc - ended_dt).total_seconds() <= 1200


async def evaluate_opportunistic_care_window(
    db: aiosqlite.Connection,
    *,
    now_utc: datetime | None = None,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Evaluate zero-token natural break window for checking in on a mature open loop."""
    ref_utc = _utc_now(now_utc)
    cfg = await get_proactive_config(db)
    if not cfg.proactive_enabled or not cfg.feature_proactive_enabled or not cfg.open_loop_opportunistic_care_enabled:
        return False, "opportunistic_care_disabled", None

    tz_row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone
    now_local, _ = get_local_now(tz_name, now_utc=ref_utc)
    if is_in_quiet_hours(now_local, cfg.quiet_start, cfg.quiet_end):
        return False, "quiet_hours", None

    last_row = await (await db.execute("SELECT value FROM app_settings WHERE key = ?", (OPPORTUNISTIC_LAST_AT_KEY,))).fetchone()
    last_opp = _parse_utc(str(last_row["value"])) if last_row else None
    if last_opp and (ref_utc - last_opp) < timedelta(hours=OPPORTUNISTIC_COOLDOWN_HOURS):
        return False, "opportunistic_cooldown", None

    notif_row = await (
        await db.execute("SELECT created_at FROM notifications WHERE source_type IN ('proactive', 'reminder') ORDER BY id DESC LIMIT 1")
    ).fetchone()
    last_notif = _parse_utc(str(notif_row["created_at"])) if notif_row else None
    if last_notif and (ref_utc - last_notif) < timedelta(hours=RECENT_PROACTIVE_GAP_HOURS):
        return False, "recent_proactive_sent", None

    mature = await list_mature_open_loops(db, now_utc=ref_utc, limit=1)
    if not mature:
        return False, "no_mature_open_loop", None

    if pomodoro_manager.get_status().status == "running":
        return False, "pomodoro_running", None
    just_finished_pomo = await _was_pomodoro_just_finished(db, ref_utc)

    sched_ok, _ = await evaluate_active_schedule_busy(db, now_utc=ref_utc)
    if not sched_ok:
        return False, "busy_in_schedule", None

    msg_row = await (
        await db.execute("SELECT created_at FROM messages WHERE role IN ('user', 'assistant') ORDER BY id DESC LIMIT 1")
    ).fetchone()
    last_msg = _parse_utc(str(msg_row["created_at"])) if msg_row else None
    if last_msg and (ref_utc - last_msg) < timedelta(minutes=RECENT_CHAT_GAP_MINUTES):
        return False, "recent_chat_active", None

    p_status = await presence_engine.get_status(db, now_utc=ref_utc)
    if p_status.config.presence_host_enabled or p_status.config.break_engine_enabled:
        if p_status.presence_state == "away":
            return False, "user_away_from_desk", None
        if p_status.is_fullscreen and p_status.config.break_pause_during_fullscreen:
            return False, "fullscreen_paused", None
        if not just_finished_pomo and p_status.idle_sec < RELAXED_IDLE_MIN_SEC:
            return False, "user_actively_typing", None

    return True, ("golden_window" if just_finished_pomo else "relaxed_window"), mature[0]


async def run_opportunistic_open_loop_care(
    db: aiosqlite.Connection,
    *,
    force: bool = False,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Send a gentle 1-2 sentence friend check-in during a natural break window."""
    ref_utc = _utc_now(now_utc)
    if force:
        mature = await list_mature_open_loops(db, now_utc=ref_utc, limit=1)
        if not mature:
            return {"status": "skipped", "reason": "no_mature_open_loop", "loop_id": None}
        window_reason, loop = "forced", mature[0]
    else:
        allowed, window_reason, loop = await evaluate_opportunistic_care_window(db, now_utc=ref_utc)
        if not allowed or loop is None:
            return {"status": "skipped", "reason": window_reason, "loop_id": None}

    active_persona = await get_active_persona_row(db)
    active_pid = int(active_persona["id"]) if active_persona else 1
    raw_md = str(active_persona["content_md"]) if active_persona else DEFAULT_PERSONA_MD
    s_rows = await (await db.execute("SELECT key, value FROM app_settings WHERE key IN ('user_name', 'bot_name')")).fetchall()
    s_map = {str(r["key"]): str(r["value"]) for r in s_rows}
    persona_md = raw_md.replace("{{USER_NAME}}", s_map.get("user_name") or "Master").replace("{{BOT_NAME}}", s_map.get("bot_name") or "W.A.S.A.T.")
    l1_block = await format_l1_profile_markdown(db)
    orig_pid, orig_name = loop.get("origin_persona_id"), str(loop.get("origin_persona_name") or "").strip()
    handoff = (
        f"這件事原本是跟 {orig_name} 聊到的，請自然帶出「聽{orig_name}提起…」的語氣，絕不模仿對方口癖。"
        if orig_name and orig_pid is not None and int(orig_pid) != active_pid
        else ""
    )
    sys_msg = (
        f"{persona_md}\n\n## L1 User Profile\n{l1_block or 'None'}\n\n## Opportunistic Gentle Check-in\n"
        "現在是使用者剛好喘口氣的空檔。請以真正朋友的口氣，用 1～2 句簡短自然的話關心以下先前惦記的事；"
        "嚴禁出現『系統提醒』『排程通知』或催促問卷語氣。"
    )
    usr_msg = f"- 惦記事件: {loop['title']}\n- 背景脈絡: {loop['context_note'] or '無'}" + (f"\n- 交接提示: {handoff}" if handoff else "")
    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}], tools=None, temperature=0.7)
        content = (resp.content or "").strip()
    except (LLMConfigurationError, OSError, RuntimeError, ValueError, TimeoutError) as exc:
        logger.warning("Opportunistic open-loop care LLM unavailable: %s", exc)
        return {"status": "skipped", "reason": "llm_unavailable", "loop_id": int(loop["id"])}
    if not content:
        return {"status": "skipped", "reason": "empty_llm_reply", "loop_id": int(loop["id"])}

    title_label = f"惦記：{str(loop['title'])[:12]}"
    avatar_mood = await resolve_proactive_avatar_mood(db, title_label, content)
    notif = await create_notification(
        db, "proactive", title_label, content,
        source_id=int(loop["id"]), avatar_mood=avatar_mood, ttl_hours=6, now_utc=ref_utc,
    )
    conv_id, msg_id = await append_proactive_message_to_daily_conversation(db, content, now_utc=ref_utc, persona_id=active_pid)
    await mark_open_loop_followed_up(db, int(loop["id"]), next_delay_hours=24, now_utc=ref_utc)
    now_iso = ref_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    await db.execute(
        "INSERT INTO app_settings (key, value, is_secret, updated_at) VALUES (?, ?, 0, datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')",
        (OPPORTUNISTIC_LAST_AT_KEY, now_iso),
    )
    await db.commit()
    await event_bus.publish(
        ProactiveMessageEvent(
            rule_id=0, rule_name=title_label, conversation_id=conv_id, message_id=msg_id,
            notification_id=notif.id, content=content, avatar_mood=avatar_mood,
            chat_push=True, persona_id=active_pid,
        )
    )
    return {
        "status": "triggered", "reason": window_reason, "loop_id": int(loop["id"]),
        "notification_id": notif.id, "conversation_id": conv_id, "message_id": msg_id, "content": content,
    }
