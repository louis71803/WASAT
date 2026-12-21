"""Helper utilities for proactive LLM error diagnostics, row mapping, and notification recording."""

from datetime import datetime, time

import aiosqlite

from app.agent.daily_rotation import append_proactive_message_to_daily_conversation
from app.notifications.service import create_notification
from app.proactive.schemas import ProactiveRuleResponse

PROACTIVE_LAST_LLM_ERROR_KEY = "proactive_last_llm_error"
GENTLE_FALLBACK_MESSAGE = "記得稍微休息一下、照顧好自己喔！"


def parse_hhmm(hhmm: str, fallback: time) -> time:
    """Parse HH:MM string into a time object with safe fallback."""
    try:
        parts = hhmm.strip().split(":")
        return time(int(parts[0]), int(parts[1]))
    except (ValueError, IndexError):
        return fallback


def row_to_proactive_rule(row: aiosqlite.Row) -> ProactiveRuleResponse:
    """Convert a proactive_rules SQLite row into ProactiveRuleResponse."""
    return ProactiveRuleResponse(
        id=int(row["id"]),
        name=str(row["name"]),
        rule_type=str(row["rule_type"]),
        trigger_type=str(row["trigger_type"]),
        interval_minutes=int(row["interval_minutes"]) if row["interval_minutes"] is not None else None,
        time_of_day=str(row["time_of_day"]) if row["time_of_day"] else None,
        day_of_week=str(row["day_of_week"]) if row["day_of_week"] else None,
        day_of_month=int(row["day_of_month"]) if row["day_of_month"] is not None else None,
        cron_expr=str(row["cron_expr"]) if row["cron_expr"] else None,
        prompt_hint=str(row["prompt_hint"] or ""),
        enabled=bool(row["enabled"]),
        desk_only=bool(dict(row).get("desk_only", 0)),
        last_triggered_at=str(row["last_triggered_at"]) if row["last_triggered_at"] else None,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


async def save_proactive_llm_error(
    db: aiosqlite.Connection,
    error_text: str | None,
) -> None:
    """Persist or clear the latest proactive Worker LLM failure diagnostic in app_settings."""
    cleaned = (error_text or "").strip()[:300]
    await db.execute(
        """
        INSERT INTO app_settings (key, value, is_secret, updated_at)
        VALUES (?, ?, 0, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
        """,
        (PROACTIVE_LAST_LLM_ERROR_KEY, cleaned),
    )
    await db.commit()


async def record_proactive_delivery(
    db: aiosqlite.Connection,
    rule: ProactiveRuleResponse,
    content: str,
    now_local: datetime,
    *,
    write_to_chat: bool = True,
    now_utc: datetime | None = None,
) -> tuple[int, int | None, int | None]:
    """Persist standalone notification, optionally append to shared daily thread, and stamp rule."""
    notif = await create_notification(
        db,
        "proactive",
        rule.name,
        content,
        source_id=rule.id,
        avatar_mood="happy",
        ttl_hours=6,
        now_utc=now_utc,
    )
    conv_id: int | None = None
    msg_id: int | None = None
    if write_to_chat:
        conv_id, msg_id = await append_proactive_message_to_daily_conversation(
            db, content, now_utc=now_utc
        )
    await db.execute(
        "UPDATE proactive_rules SET last_triggered_at = ?, updated_at = datetime('now') WHERE id = ?",
        (now_local.isoformat(timespec="seconds"), rule.id),
    )
    await db.commit()
    return notif.id, conv_id, msg_id
