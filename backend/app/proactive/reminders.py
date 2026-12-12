"""Helper functions for reminder personification triggered by APScheduler."""

import logging
import sqlite3

import aiosqlite

from app.agent.persona import get_local_now
from app.core.config import get_settings
from app.core.database import get_db_connection
from app.core.events import (
    EventBus,
    ProactiveMessageEvent,
    ReminderTriggeredEvent,
    event_bus,
)
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_provider
from app.proactive.prompt_builder import assemble_reminder_prompt
from app.proactive.schemas import ProactiveConfigResponse

logger = logging.getLogger("proactive.reminders")


def fallback_reminder_text(title: str, description: str) -> str:
    """Return a warm default reminder template when Worker LLM is unconfigured or fails."""
    clean_title = title.strip() or "排程提醒"
    clean_desc = description.strip()
    if clean_desc and clean_desc != clean_title:
        return f"⏰ 提醒時間到囉！「{clean_title}」— {clean_desc}，準備開始了嗎？需要幫你開番茄鐘也可以跟我說喔！"
    return f"⏰ 提醒時間到囉！該處理「{clean_title}」了，需要幫你開啟番茄鐘嗎？"


async def handle_reminder_triggered(
    event: ReminderTriggeredEvent,
    cfg: ProactiveConfigResponse,
    db: aiosqlite.Connection | None = None,
) -> tuple[int, int, str]:
    """Personify user-scheduled reminders via Worker LLM, write to latest chat, and push ProactiveMessageEvent."""
    desc = (event.description or event.message or "").strip()

    async def _process(conn: aiosqlite.Connection) -> tuple[int, int, str]:
        tz_cur = await conn.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
        tz_row = await tz_cur.fetchone()
        tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone
        now_local, resolved_tz = get_local_now(tz_name)

        content = ""
        try:
            llm = await get_llm_client_for_provider(conn, cfg.worker_provider_id)
            messages = await assemble_reminder_prompt(
                conn,
                kind=event.kind,
                title=event.title,
                description=desc,
                remind_at=event.remind_at,
                now_local=now_local,
                tz_label=resolved_tz,
            )
            resp = await llm.chat(messages=messages, tools=None, temperature=0.7)
            content = resp.content.strip()
        except (LLMConfigurationError, OSError, RuntimeError, ValueError) as exc:
            logger.warning("Worker LLM unavailable for reminder %s, using fallback: %s", event.item_id, exc)
            content = ""

        if not content:
            content = fallback_reminder_text(event.title, desc)

        conv_cur = await conn.execute(
            "SELECT id FROM conversations WHERE is_archived = 0 ORDER BY updated_at DESC, id DESC LIMIT 1"
        )
        conv_row = await conv_cur.fetchone()
        if conv_row:
            conv_id = int(conv_row["id"])
        else:
            ins = await conn.execute(
                "INSERT INTO conversations (title, channel, is_archived, created_at, updated_at) VALUES ('日常陪伴對話', 'web', 0, datetime('now'), datetime('now'))"
            )
            conv_id = ins.lastrowid or 1

        ins_msg = await conn.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'assistant', ?, datetime('now'))",
            (conv_id, content),
        )
        msg_id = ins_msg.lastrowid or 1
        await conn.execute("UPDATE conversations SET updated_at = datetime('now') WHERE id = ?", (conv_id,))
        await conn.commit()
        return conv_id, msg_id, content

    if db is not None:
        conv_id, msg_id, content = await _process(db)
    else:
        try:
            async with get_db_connection() as conn:
                conv_id, msg_id, content = await _process(conn)
        except (sqlite3.Error, OSError) as exc:
            logger.error("Failed persisting reminder %s: %s", event.item_id, exc)
            return 0, 0, ""

    await event_bus.publish(
        ProactiveMessageEvent(
            rule_id=0,
            rule_name=event.title,
            conversation_id=conv_id,
            message_id=msg_id,
            content=content,
            avatar_mood="happy",
        )
    )
    return conv_id, msg_id, content


def bind_reminder_event_bus(bus: EventBus | None = None) -> None:
    """Subscribe reminder handler to the central EventBus."""
    target_bus = bus or event_bus

    async def _on_reminder(event: ReminderTriggeredEvent) -> None:
        async with get_db_connection() as conn:
            from app.proactive.service import get_proactive_config
            cfg = await get_proactive_config(conn)
        await handle_reminder_triggered(event, cfg)

    target_bus.subscribe(ReminderTriggeredEvent, _on_reminder)
