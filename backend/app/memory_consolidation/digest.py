"""Optional daily auto-digest generator for days without a diary entry (aggregates notifications)."""

import logging
from collections import defaultdict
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

_KIND_LABELS = {"schedule": "行程", "todo": "待辦", "reminder": "提醒"}
_STATUS_LABELS = {"done": "已完成", "pending": "待處理", "cancelled": "已取消"}
_NOTIF_STATUS_LABELS = {"done": "完成", "dismissed": "略過", "expired": "逾時", "pending": "待確認"}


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


def aggregate_notification_summaries(rows: list[tuple[str, str]]) -> list[str]:
    """Group duplicate notifications by (title, status) into compact Chinese counts."""
    grouped: dict[str, dict[str, int]] = defaultdict(dict)
    for title, status in rows:
        clean_title = (title or "提醒").strip() or "提醒"
        clean_status = (status or "pending").strip().lower()
        grouped[clean_title][clean_status] = grouped[clean_title].get(clean_status, 0) + 1

    summaries: list[str] = []
    for title, counts in grouped.items():
        parts = [
            f"{_NOTIF_STATUS_LABELS.get(st, st)} {cnt}"
            for st in ("done", "dismissed", "expired", "pending")
            if (cnt := counts.get(st, 0)) > 0
        ]
        summaries.append(f"{title}（{'／'.join(parts)}）" if parts else title)
    return summaries


async def _collect_day_materials(
    db: aiosqlite.Connection,
    target_date: str,
    tz_name: str,
) -> dict[str, list[str]]:
    """Collect messages, natural-language schedules, habit check-ins, and aggregated notifications."""
    sql_start, sql_end, iso_start, iso_end = _local_date_utc_bounds(target_date, tz_name)

    msg_rows = await (
        await db.execute(
            """
            SELECT m.role, m.content, p.name AS persona_name
            FROM messages m
            LEFT JOIN conversations c ON c.id = m.conversation_id
            LEFT JOIN personas p ON p.id = c.persona_id
            WHERE m.role IN ('user', 'assistant')
              AND m.created_at >= ? AND m.created_at < ?
            ORDER BY m.id ASC
            LIMIT 40
            """,
            (sql_start, sql_end),
        )
    ).fetchall()
    msgs: list[str] = []
    for r in msg_rows:
        body = str(r["content"] or "").strip()[:180]
        if not body:
            continue
        p_name = str(r["persona_name"] or "").strip()
        role_lbl = f"assistant({p_name})" if (str(r["role"]) == "assistant" and p_name) else str(r["role"])
        msgs.append(f"{role_lbl}: {body}")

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
    scheds = [
        f"{_KIND_LABELS.get(str(r['kind']), '行程')}「{r['title']}」（{_STATUS_LABELS.get(str(r['status']), str(r['status']))}）"
        for r in sched_rows
    ]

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
            ORDER BY id ASC LIMIT 100
            """,
            (iso_start, iso_end),
        )
    ).fetchall()
    notifs = aggregate_notification_summaries(
        [(str(r["title"]), str(r["status"])) for r in notif_rows]
    )

    return {"messages": msgs, "schedules": scheds, "habits": habits, "notifications": notifs}


async def generate_daily_auto_digest(
    db: aiosqlite.Connection,
    target_date: str,
) -> bool:
    """Create an optional auto_digest diary entry via Worker LLM; skips cleanly if LLM fails."""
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

    material_prompt = (
        f"日期：{target_date}\n"
        f"行程：{'; '.join(materials['schedules']) or '無'}\n"
        f"習慣：{'; '.join(materials['habits']) or '無'}\n"
        f"通知履約：{'; '.join(materials['notifications']) or '無'}\n"
        f"對話節錄：\n" + ("\n".join(materials["messages"][:20]) or "無")
    )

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
                        "（繁體中文），只根據事實彙整，不捏造事件，不使用生硬系統標籤，直接輸出正文。"
                    ),
                },
                {"role": "user", "content": material_prompt},
            ],
            tools=None,
            temperature=0.5,
        )
        content = (resp.content or "").strip()[:1200]
    except (LLMConfigurationError, OSError, RuntimeError, ValueError, TimeoutError) as exc:
        logger.warning("Auto-digest skipped for %s because Worker LLM failed: %s", target_date, exc)
        return False

    if not content:
        logger.warning("Auto-digest skipped for %s because Worker LLM returned empty content.", target_date)
        return False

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
