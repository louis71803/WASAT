"""EventBus bridge personifying wellness break reminders into today's shared main conversation."""

import logging
import sqlite3
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

import aiosqlite

from app.agent.daily_rotation import append_proactive_message_to_daily_conversation
from app.agent.memory import format_l1_profile_markdown
from app.agent.persona import (
    DEFAULT_PERSONA_MD,
    ensure_default_persona,
    get_local_now,
    resolve_active_persona_id,
)
from app.core.config import get_settings
from app.core.database import get_db_connection
from app.core.events import (
    BreakTriggeredEvent,
    EventBus,
    ProactiveMessageEvent,
    event_bus,
)
from app.core.persona_vars import render_persona_placeholders
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.proactive.prompt_builder import parse_bool_setting

logger = logging.getLogger("proactive.break_bridge")


async def _assemble_break_prompt(
    db: aiosqlite.Connection,
    event: BreakTriggeredEvent,
    settings_map: dict[str, str],
    *,
    persona_id: int | None = None,
) -> list[dict[str, Any]]:
    """Build a short persona-driven prompt turning a wellness break into 1-2 casual spoken lines."""
    await ensure_default_persona(db)
    p_row = (
        await (await db.execute("SELECT content_md FROM personas WHERE id = ?", (persona_id,))).fetchone()
        if persona_id is not None
        else None
    )
    if p_row is None:
        p_row = await (await db.execute("SELECT content_md FROM personas WHERE is_active = 1 LIMIT 1")).fetchone()
    raw_md = str(p_row["content_md"]) if p_row else DEFAULT_PERSONA_MD
    user_name = settings_map.get("user_name") or "Master"
    bot_name = settings_map.get("bot_name") or settings_map.get("assistant_name") or "W.A.S.A.T."
    persona_text = render_persona_placeholders(raw_md, user_name=user_name, bot_name=bot_name)
    l1_block = await format_l1_profile_markdown(db)
    tz_name = (settings_map.get("timezone") or "").strip() or get_settings().wasat_timezone
    now_local, tz_label = get_local_now(tz_name)
    kind_label = "長休息伸展" if event.break_type == "long" else "20-20-20 護眼微休息"

    sys_content = (
        f"{persona_text}\n\n"
        f"## L1 User Profile\n{l1_block or 'None'}\n\n"
        "## Wellness Break Companion Nudge\n"
        "請用你的人設語氣，把下方的護眼／喝水／伸展微休息建議轉寫成 1～2 句自然、活潑、像真人在旁邊聊天的口語提醒。\n"
        "要求：\n"
        "1. 簡短親切，絕不寫成制式長篇公告，也不要出現『系統通知』『微休息觸發』等生硬字眼。\n"
        "2. 如有需要可用 `|||` 分成 2 則短氣泡，並跟隨使用者慣用語言。"
    )
    user_content = (
        f"- 當前當地時間: {now_local.strftime('%Y-%m-%d %H:%M')} ({tz_label})\n"
        f"- 休息類型: {kind_label}（建議時長 {event.duration_sec} 秒）\n"
        f"- 主題: {event.title}\n"
        f"- 原始健康建議: {event.suggestion}"
    )
    return [
        {"role": "system", "content": sys_content},
        {"role": "user", "content": user_content},
    ]


async def handle_break_triggered(
    event: BreakTriggeredEvent,
    *,
    db: aiosqlite.Connection | None = None,
    bus: EventBus | None = None,
    db_factory: Callable[[], AbstractAsyncContextManager[aiosqlite.Connection]] = get_db_connection,
) -> tuple[int, int, str] | None:
    """Personify BreakTriggeredEvent via Worker LLM, persist to daily thread, and publish event."""
    target_bus = bus or event_bus

    async def _process(conn: aiosqlite.Connection) -> tuple[int, int, str, int, bool] | None:
        cur = await conn.execute(
            """
            SELECT key, value FROM app_settings
            WHERE key IN ('break_notify_discord', 'timezone', 'user_name', 'bot_name', 'assistant_name')
            """
        )
        s_map = {str(r["key"]): str(r["value"]) for r in await cur.fetchall()}
        want_discord = parse_bool_setting(s_map.get("break_notify_discord"), default=False)

        locked_pid = await resolve_active_persona_id(conn)
        persona_text = ""
        try:
            llm = await get_llm_client_for_role(conn, "worker")
            messages = await _assemble_break_prompt(conn, event, s_map, persona_id=locked_pid)
            resp = await llm.chat(messages=messages, tools=None, temperature=0.75)
            persona_text = resp.content.strip()
        except (LLMConfigurationError, OSError, RuntimeError, ValueError) as exc:
            logger.warning("Worker LLM unavailable for break %s, falling back: %s", event.break_id, exc)
            persona_text = ""

        if not persona_text:
            persona_text = event.suggestion.strip() or f"起來休息一下吧！{event.title}"

        if event.notification_id is not None:
            clean_notif_msg = persona_text.replace("|||", "\n").strip()
            if clean_notif_msg:
                await conn.execute(
                    "UPDATE notifications SET message = ? WHERE id = ?",
                    (clean_notif_msg, event.notification_id),
                )

        conv_id, msg_id = await append_proactive_message_to_daily_conversation(
            conn, persona_text, persona_id=locked_pid
        )
        return conv_id, msg_id, persona_text, locked_pid, want_discord

    result: tuple[int, int, str, int, bool] | None = None
    if db is not None:
        result = await _process(db)
    else:
        try:
            async with db_factory() as conn:
                result = await _process(conn)
        except (sqlite3.Error, OSError) as exc:
            logger.error("Failed processing BreakTriggeredEvent %s: %s", event.break_id, exc)
            return None

    if result is None:
        return None

    conv_id, msg_id, persona_text, locked_pid, want_discord = result
    await target_bus.publish(
        ProactiveMessageEvent(
            rule_id=0,
            rule_name=event.title,
            conversation_id=conv_id,
            message_id=msg_id,
            content=persona_text,
            avatar_mood="happy",
            notification_id=event.notification_id,
            discord_push=want_discord,
            persona_id=locked_pid,
        )
    )
    return conv_id, msg_id, persona_text


def bind_break_bridge_event_bus(
    bus: EventBus | None = None,
    *,
    db_factory: Callable[[], AbstractAsyncContextManager[aiosqlite.Connection]] = get_db_connection,
) -> None:
    """Subscribe wellness break personification bridge to BreakTriggeredEvent."""
    target_bus = bus or event_bus

    async def _on_break_triggered(event: BreakTriggeredEvent) -> None:
        await handle_break_triggered(event, bus=target_bus, db_factory=db_factory)

    target_bus.subscribe(BreakTriggeredEvent, _on_break_triggered)
