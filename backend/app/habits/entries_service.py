"""Business logic for habit_entries CRUD, 1:1 habit_logs sync, archive, and growth stats."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

import aiosqlite

from app.core.events import HabitChangedEvent, HabitLoggedEvent, event_bus
from app.habits.enrichment import enrich_habit_row, get_user_local_today
from app.habits.entries_schemas import (
    HabitEntryCreate,
    HabitEntryCreateResponse,
    HabitEntryResponse,
    HabitEntryUpdate,
)
from app.habits.entries_stats import get_habit_growth_stats
from app.habits.pace import to_log_int_count
from app.habits.schemas import HabitResponse


def _parse_json_dict(raw: Any) -> dict[str, Any]:
    try:
        parsed = json.loads(str(raw or "{}"))
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _parse_json_list(raw: Any) -> list[str]:
    try:
        parsed = json.loads(str(raw or "[]"))
        return [str(x) for x in parsed] if isinstance(parsed, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def _row_to_entry(row: aiosqlite.Row) -> HabitEntryResponse:
    d = dict(row)
    return HabitEntryResponse(
        id=int(d["id"]),
        habit_id=int(d["habit_id"]),
        habit_log_id=int(d["habit_log_id"]) if d.get("habit_log_id") is not None else None,
        log_date=str(d["log_date"]),
        amount=round(float(d["amount"] or 0.0), 2),
        summary=str(d.get("summary") or ""),
        content_md=str(d.get("content_md") or ""),
        metrics=_parse_json_dict(d.get("metrics_json")),
        tags=_parse_json_list(d.get("tags_json")),
        source=str(d.get("source") or "web"),
        created_at=str(d["created_at"]),
        updated_at=str(d["updated_at"]),
    )


async def create_habit_entry(
    db: aiosqlite.Connection,
    habit_id: int,
    payload: HabitEntryCreate,
    now_utc: datetime | None = None,
) -> HabitEntryCreateResponse | None:
    """Create a habit_entries row with 1:1 paired habit_logs sync and deterministic progress_to delta."""
    habit_row = await (await db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,))).fetchone()
    if not habit_row:
        return None

    today = await get_user_local_today(db, now_utc=now_utc)
    target_date_str = payload.log_date or today.isoformat()
    before = await enrich_habit_row(db, habit_row, today)

    if payload.progress_to is not None:
        delta = round(float(payload.progress_to) - before.total_progress, 2)
        if delta <= 0:
            raise ValueError(
                f"目前累計進度已達 {before.total_progress:g} {before.unit}，"
                f"輸入的 {payload.progress_to:g} 未超過現有進度，已略過以避免寫入負數。"
            )
        effective_amount = delta
    else:
        effective_amount = round(float(payload.amount if payload.amount is not None else 1.0), 2)

    clean_summary = payload.summary.strip()
    clean_content = payload.content_md.strip()
    log_note = (clean_summary or clean_content)[:200]

    habit_log_id: int | None = None
    int_count = to_log_int_count(effective_amount)
    if int_count > 0:
        log_ins = await db.execute(
            "INSERT INTO habit_logs (habit_id, log_date, count, note, created_at) VALUES (?, ?, ?, ?, datetime('now'))",
            (habit_id, target_date_str, int_count, log_note),
        )
        habit_log_id = int(log_ins.lastrowid or 1)

    ent_ins = await db.execute(
        """
        INSERT INTO habit_entries (
            habit_id, habit_log_id, log_date, amount, summary, content_md,
            metrics_json, tags_json, source, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
        """,
        (
            habit_id,
            habit_log_id,
            target_date_str,
            effective_amount,
            clean_summary,
            clean_content,
            json.dumps(payload.metrics, ensure_ascii=False),
            json.dumps(payload.tags, ensure_ascii=False),
            payload.source,
        ),
    )
    await db.commit()

    entry_row = await (await db.execute("SELECT * FROM habit_entries WHERE id = ?", (int(ent_ins.lastrowid or 1),))).fetchone()
    assert entry_row is not None
    after = await enrich_habit_row(db, habit_row, today)

    if habit_log_id is not None:
        await event_bus.publish(
            HabitLoggedEvent(
                habit_id=habit_id,
                habit_name=after.name,
                count=int_count,
                today_total=after.today_count,
                target_per_day=after.target_per_day,
                current_streak=after.current_streak,
                note=log_note,
            )
        )

    return HabitEntryCreateResponse(
        entry=_row_to_entry(entry_row),
        habit=after,
        amount_logged=effective_amount,
    )


async def list_habit_entries(
    db: aiosqlite.Connection,
    habit_id: int,
    *,
    keyword: str | None = None,
    days: int | None = None,
    limit: int = 50,
    now_utc: datetime | None = None,
) -> list[HabitEntryResponse]:
    """List habit entries newest-first with optional trailing day window and keyword filter."""
    sql = "SELECT * FROM habit_entries WHERE habit_id = ?"
    params: list[Any] = [habit_id]

    if days is not None and days > 0:
        today = await get_user_local_today(db, now_utc=now_utc)
        cutoff = (today - timedelta(days=max(1, int(days)) - 1)).isoformat()
        sql += " AND log_date >= ?"
        params.append(cutoff)

    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        sql += " AND (summary LIKE ? OR content_md LIKE ? OR tags_json LIKE ?)"
        params.extend([like, like, like])

    sql += " ORDER BY log_date DESC, id DESC LIMIT ?"
    params.append(max(1, min(200, int(limit))))
    rows = await (await db.execute(sql, params)).fetchall()
    return [_row_to_entry(r) for r in rows]


async def update_habit_entry(
    db: aiosqlite.Connection,
    entry_id: int,
    patch: HabitEntryUpdate,
) -> HabitEntryResponse | None:
    """Update a habit entry and keep its paired habit_logs row 1:1 synchronized."""
    existing = await (await db.execute("SELECT * FROM habit_entries WHERE id = ?", (entry_id,))).fetchone()
    if not existing:
        return None
    ex = dict(existing)

    new_amount = round(float(patch.amount), 2) if patch.amount is not None else round(float(ex["amount"]), 2)
    new_date = patch.log_date if patch.log_date is not None else str(ex["log_date"])
    new_summary = patch.summary.strip() if patch.summary is not None else str(ex["summary"] or "")
    new_content = patch.content_md.strip() if patch.content_md is not None else str(ex["content_md"] or "")
    new_metrics_json = (
        json.dumps(patch.metrics, ensure_ascii=False)
        if patch.metrics is not None
        else str(ex["metrics_json"] or "{}")
    )
    new_tags_json = (
        json.dumps(patch.tags, ensure_ascii=False)
        if patch.tags is not None
        else str(ex["tags_json"] or "[]")
    )

    log_id: int | None = int(ex["habit_log_id"]) if ex.get("habit_log_id") is not None else None
    int_count = to_log_int_count(new_amount)
    log_note = (new_summary or new_content)[:200]

    if int_count > 0:
        if log_id is not None:
            await db.execute(
                "UPDATE habit_logs SET log_date = ?, count = ?, note = ? WHERE id = ?",
                (new_date, int_count, log_note, log_id),
            )
        else:
            ins = await db.execute(
                "INSERT INTO habit_logs (habit_id, log_date, count, note, created_at) VALUES (?, ?, ?, ?, datetime('now'))",
                (int(ex["habit_id"]), new_date, int_count, log_note),
            )
            log_id = int(ins.lastrowid or 1)
    elif log_id is not None:
        await db.execute("DELETE FROM habit_logs WHERE id = ?", (log_id,))
        log_id = None

    await db.execute(
        """
        UPDATE habit_entries
        SET habit_log_id = ?, log_date = ?, amount = ?, summary = ?, content_md = ?,
            metrics_json = ?, tags_json = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (log_id, new_date, new_amount, new_summary, new_content, new_metrics_json, new_tags_json, entry_id),
    )
    await db.commit()
    updated = await (await db.execute("SELECT * FROM habit_entries WHERE id = ?", (entry_id,))).fetchone()
    return _row_to_entry(updated) if updated else None


async def delete_habit_entry(db: aiosqlite.Connection, entry_id: int) -> bool:
    """Delete a habit entry and its paired habit_logs row cleanly."""
    existing = await (await db.execute("SELECT habit_log_id FROM habit_entries WHERE id = ?", (entry_id,))).fetchone()
    if not existing:
        return False
    log_id = existing["habit_log_id"]
    await db.execute("DELETE FROM habit_entries WHERE id = ?", (entry_id,))
    if log_id is not None:
        await db.execute("DELETE FROM habit_logs WHERE id = ?", (int(log_id),))
    await db.commit()
    return True


async def archive_habit_completed(
    db: aiosqlite.Connection,
    habit_id: int,
    now_utc: datetime | None = None,
) -> HabitResponse | None:
    """Archive a completed habit into the finished library, stamping completed_at while preserving logs/notes."""
    existing = await (await db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,))).fetchone()
    if not existing:
        return None
    await db.execute(
        "UPDATE habits SET archived = 1, completed_at = COALESCE(completed_at, datetime('now')) WHERE id = ?",
        (habit_id,),
    )
    await db.commit()
    today = await get_user_local_today(db, now_utc=now_utc)
    updated_row = await (await db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,))).fetchone()
    assert updated_row is not None
    await event_bus.publish(HabitChangedEvent(habit_id=habit_id))
    return await enrich_habit_row(db, updated_row, today)


__all__ = [
    "archive_habit_completed",
    "create_habit_entry",
    "delete_habit_entry",
    "get_habit_growth_stats",
    "list_habit_entries",
    "update_habit_entry",
]
