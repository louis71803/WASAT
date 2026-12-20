"""Silent daily auto-digest generator for days without a diary entry."""

import logging
from datetime import UTC, date, datetime, time, timedelta

import aiosqlite

from app.agent.persona import get_local_now
from app.core.config import get_settings
from app.diary.schemas import DiaryEntryCreate
from app.diary.service import create_diary_entry
from app.llm import factory as llm_factory
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_provider, get_llm_client_for_role

logger = logging.getLogger("memory_consolidation.digest")


def _local_date_utc_bounds(target_date: str, tz_name: str) -> tuple[str, str, str, str]:
    """Return UTC SQLite datetime & ISO bounds for a local YYYY-MM-DD date."""
    d = date.fromisoformat(target_date)
    local_sample, _ = get_local_now(tz_name)
    tz = local_sample.tzinfo
    start_local = datetime.combine(d, time.min, tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    start_utc = start_local.astimezone(UTC)
    end_utc = end_local.astimezone(UTC)
    return (
        start_utc.strftime("%Y-%m-%d %H:%M:%S"),
        end_utc.strftime("%Y-%m-%d %H:%M:%S"),
        start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


async def _collect_day_materials(
    db: aiosqlite.Connection,
    target_date: str,
    tz_name: str,
) -> dict[str, list[str]]:
    """Collect messages, schedules, habit check-ins, and notifications for target_date."""
    sql_start, sql_end, iso_start, iso_end = _local_date_utc_bounds(target_date, tz_name)

    msg_rows = await (
        await db.execute(
            """
            SELECT role, content FROM messages
            WHERE role IN ('user', 'assistant')
              AND created_at >= ? AND created_at < ?
            ORDER BY id ASC
            LIMIT 40
            """,
            (sql_start, sql_end),
        )
    ).fetchall()
    msgs = [f"{r['role']}: {str(r['content']).strip()[:120]}" for r in msg_rows if str(r["content"]).strip()]

    sched_rows = await (
        await db.execute(
            """
            SELECT title, kind, status FROM schedule_items
            WHERE substr(COALESCE(start_at, remind_at, created_at), 1, 10) = ?
            ORDER BY id ASC LIMIT 20
            """,
            (target_date,),
        )
    ).fetchall()
    scheds = [f"[{r['kind']}/{r['status']}] {r['title']}" for r in sched_rows]

    habit_rows = await (
        await db.execute(
            """
            SELECT h.name, l.count, h.unit FROM habit_logs l
            JOIN habits h ON h.id = l.habit_id
            WHERE l.log_date = ?
            ORDER BY l.id ASC LIMIT 20
            """,
            (target_date,),
        )
    ).fetchall()
    habits = [f"{r['name']} ×{r['count']}{r['unit']}" for r in habit_rows]

    notif_rows = await (
        await db.execute(
            """
            SELECT title, status FROM notifications
            WHERE created_at >= ? AND created_at < ?
            ORDER BY id ASC LIMIT 20
            """,
            (iso_start, iso_end),
        )
    ).fetchall()
    notifs = [f"{r['title']} ({r['status']})" for r in notif_rows]

    return {"messages": msgs, "schedules": scheds, "habits": habits, "notifications": notifs}


def _build_fallback_summary(target_date: str, materials: dict[str, list[str]]) -> str:
    """Build a crisp deterministic structured summary when Worker LLM is offline."""
    lines = [f"### {target_date} 每日自動日誌摘要"]
    if materials["schedules"]:
        lines.append("- **行程與待辦**：" + "、".join(materials["schedules"][:6]))
    if materials["habits"]:
        lines.append("- **習慣打卡**：" + "、".join(materials["habits"][:6]))
    if materials["notifications"]:
        lines.append("- **提醒履約**：" + "、".join(materials["notifications"][:6]))
    if materials["messages"]:
        lines.append(f"- **對話重點**：當日共交流 {len(materials['messages'])} 則訊息。")
    return "\n".join(lines)


async def generate_daily_auto_digest(
    db: aiosqlite.Connection,
    target_date: str,
) -> bool:
    """Silently create an auto_digest diary entry for target_date if none exists yet."""
    existing = await (
        await db.execute("SELECT id FROM diary_entries WHERE entry_date = ? LIMIT 1", (target_date,))
    ).fetchone()
    if existing:
        return False

    cfg_rows = await (
        await db.execute("SELECT key, value FROM app_settings WHERE key = 'timezone'")
    ).fetchall()
    cfg = {str(r["key"]): str(r["value"]) for r in cfg_rows}
    tz_name = cfg.get("timezone") or get_settings().wasat_timezone

    materials = await _collect_day_materials(db, target_date, tz_name)
    if not any(materials.values()):
        return False

    fallback_text = _build_fallback_summary(target_date, materials)
    material_prompt = (
        f"日期：{target_date}\n"
        f"行程：{'; '.join(materials['schedules']) or '無'}\n"
        f"習慣：{'; '.join(materials['habits']) or '無'}\n"
        f"通知：{'; '.join(materials['notifications']) or '無'}\n"
        f"對話節錄：\n" + ("\n".join(materials["messages"][:20]) or "無")
    )

    content = fallback_text
    try:
        llm = (
            await get_llm_client_for_provider(db, None)
            if get_llm_client_for_provider is not llm_factory.get_llm_client_for_provider
            else await get_llm_client_for_role(db, "worker")
        )
        resp = await llm.chat(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是個人生活日誌整理助手。請根據今日資料撰寫一篇 150–300 字清爽、客觀而有溫度的每日自動日誌"
                        "（繁體中文 Markdown），只根據事實彙整，不捏造事件，直接輸出正文。"
                    ),
                },
                {"role": "user", "content": material_prompt},
            ],
            tools=None,
            temperature=0.5,
        )
        if resp.content and resp.content.strip():
            content = resp.content.strip()[:1200]
    except (LLMConfigurationError, OSError, RuntimeError, ValueError, TimeoutError) as exc:
        logger.info("Auto-digest falling back to structured summary for %s: %s", target_date, exc)

    await create_diary_entry(
        db,
        DiaryEntryCreate(
            entry_date=target_date,
            title=f"{target_date} 自動日誌",
            mood="calm",
            content=content,
            tags=["自動日誌"],
            source="auto_digest",
        ),
    )
    return True
