"""Scheduler CRUD business logic (timeline aggregation delegated to timeline.py)."""

from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.core.config import get_settings
from app.core.events import ScheduleChangedEvent, ScheduleDeletedEvent, event_bus
from app.core.schedule_categories import infer_schedule_category
from app.scheduler.schemas import (
    ScheduleItemCreate,
    ScheduleItemResponse,
    ScheduleItemUpdate,
)
from app.scheduler.timeline import get_timeline_view


def _sanitize_end_at(kind: str, start_at: str | None, end_at: str | None) -> str | None:
    """Prevent fake 00:00-23:59 all-day end_at ranges on todo/reminder items."""
    if not end_at or kind not in ("todo", "reminder"):
        return end_at
    if len(end_at.strip()) == 10:
        return None
    if start_at and len(start_at.strip()) >= 16:
        try:
            s = datetime.fromisoformat(start_at)
            e = datetime.fromisoformat(end_at)
            if int((e - s).total_seconds() // 60) >= 1430:
                return None
        except ValueError:
            pass
    return end_at


async def create_schedule_item(
    db: aiosqlite.Connection,
    item: ScheduleItemCreate,
    emit_event: bool = True,
) -> ScheduleItemResponse:
    """Insert a new schedule, todo, or reminder item into SQLite."""
    clean_end_at = _sanitize_end_at(item.kind, item.start_at, item.end_at)
    resolved_category = infer_schedule_category(item.title, item.description, item.category)
    cursor = await db.execute(
        """
        INSERT INTO schedule_items (kind, title, description, category, start_at, end_at, status, remind_at, max_delay_hours)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            item.kind,
            item.title,
            item.description,
            resolved_category,
            item.start_at,
            clean_end_at,
            item.status,
            item.remind_at,
            item.max_delay_hours,
        ),
    )
    await db.commit()
    item_id = cursor.lastrowid or 1
    created = await get_schedule_item(db, item_id)
    assert created is not None
    if emit_event:
        await event_bus.publish(
            ScheduleChangedEvent(item_id=created.id, kind=created.kind, status=created.status)
        )
    return created


async def get_schedule_item(db: aiosqlite.Connection, item_id: int) -> ScheduleItemResponse | None:
    """Fetch single schedule item by ID including synced_providers."""
    cursor = await db.execute(
        """
        SELECT s.*, GROUP_CONCAT(esl.provider) AS synced_providers_raw
        FROM schedule_items s
        LEFT JOIN external_sync_links esl
            ON esl.entity_type = 'schedule_item'
            AND esl.local_item_id = s.id
        WHERE s.id = ?
        GROUP BY s.id
        """,
        (item_id,),
    )
    row = await cursor.fetchone()
    if not row:
        return None
    d = dict(row)
    raw_providers = d.pop("synced_providers_raw", None)
    providers = [p.strip() for p in raw_providers.split(",") if p.strip()] if raw_providers else []
    return ScheduleItemResponse(**d, synced_providers=providers)


async def list_schedule_items(
    db: aiosqlite.Connection,
    kind: str | None = None,
    status: str | None = None,
    within_days: int | None = 30,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[ScheduleItemResponse]:
    """List schedule items with optional kind, status, start/end dates, and within_days horizon filter."""
    query = (
        "SELECT s.*, GROUP_CONCAT(esl.provider) AS synced_providers_raw "
        "FROM schedule_items s "
        "LEFT JOIN external_sync_links esl "
        "    ON esl.entity_type = 'schedule_item' "
        "    AND esl.local_item_id = s.id "
        "WHERE 1=1"
    )
    params: list[str] = []
    if kind:
        query += " AND s.kind = ?"
        params.append(kind)
    if status:
        query += " AND s.status = ?"
        params.append(status)
    if start_date:
        query += " AND substr(COALESCE(s.start_at, s.remind_at), 1, 10) >= ?"
        params.append(start_date[:10])
    if end_date:
        query += " AND substr(COALESCE(s.start_at, s.remind_at), 1, 10) <= ?"
        params.append(end_date[:10])
    if within_days is not None and within_days >= 0 and not (start_date or end_date):
        cutoff_iso = (datetime.now() + timedelta(days=within_days)).strftime("%Y-%m-%dT%H:%M:%S")
        query += (
            " AND (COALESCE(s.start_at, s.remind_at) IS NULL "
            "OR replace(COALESCE(s.start_at, s.remind_at), ' ', 'T') <= ?)"
        )
        params.append(cutoff_iso)
    query += " GROUP BY s.id ORDER BY COALESCE(s.start_at, s.remind_at, s.created_at) ASC"
    cursor = await db.execute(query, params)
    rows = await cursor.fetchall()
    results: list[ScheduleItemResponse] = []
    for r in rows:
        d = dict(r)
        raw_providers = d.pop("synced_providers_raw", None)
        providers = [p.strip() for p in raw_providers.split(",") if p.strip()] if raw_providers else []
        results.append(ScheduleItemResponse(**d, synced_providers=providers))
    return results


async def update_schedule_item(
    db: aiosqlite.Connection,
    item_id: int,
    patch: ScheduleItemUpdate,
    emit_event: bool = True,
) -> ScheduleItemResponse | None:
    """Update fields of an existing schedule item (resets notified_at when remind_at moves)."""
    existing = await get_schedule_item(db, item_id)
    if existing is None:
        return None
    data = patch.model_dump(exclude_none=True)
    if not data:
        return existing

    final_status = str(data.get("status", existing.status))
    remind_changed = "remind_at" in data and data["remind_at"] != existing.remind_at
    remind_rescheduled = remind_changed and final_status == "pending"

    set_clauses = [f"{k} = ?" for k in data]
    params: list[object] = list(data.values())
    if remind_rescheduled:
        set_clauses.append("notified_at = NULL")
    params.append(item_id)
    await db.execute(f"UPDATE schedule_items SET {', '.join(set_clauses)} WHERE id = ?", params)
    await db.commit()
    updated = await get_schedule_item(db, item_id)
    if updated is not None and emit_event:
        await event_bus.publish(
            ScheduleChangedEvent(
                item_id=updated.id,
                kind=updated.kind,
                status=updated.status,
                remind_rescheduled=remind_rescheduled,
            )
        )
    return updated


async def delete_schedule_item(
    db: aiosqlite.Connection,
    item_id: int,
    emit_event: bool = True,
) -> bool:
    """Delete a schedule item by ID."""
    existing = await get_schedule_item(db, item_id)
    cursor = await db.execute("DELETE FROM schedule_items WHERE id = ?", (item_id,))
    await db.commit()
    if cursor.rowcount > 0:
        if emit_event:
            await event_bus.publish(
                ScheduleDeletedEvent(item_id=item_id, kind=existing.kind if existing else "schedule")
            )
        return True
    return False


_FALLBACK_OFFSETS = {
    "Asia/Taipei": 8,
    "Asia/Tokyo": 9,
    "UTC": 0,
    "Europe/London": 0,
    "Europe/Dublin": 0,
    "Europe/Berlin": 1,
    "America/New_York": -5,
}


def _resolve_tz(tz_name: str) -> ZoneInfo | timezone:
    clean = (tz_name or "Asia/Taipei").strip() or "Asia/Taipei"
    try:
        return ZoneInfo(clean)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return timezone(timedelta(hours=_FALLBACK_OFFSETS.get(clean, 8)))


def _is_schedule_ended(
    start_at: str | None,
    end_at: str | None,
    remind_at: str | None,
    now_utc: datetime,
    local_tz: ZoneInfo | timezone,
) -> bool:
    """Return True if a schedule's effective end timestamp is strictly earlier than now."""
    ref = (end_at or start_at or remind_at or "").strip()
    if not ref:
        return False
    today_local_str = now_utc.astimezone(local_tz).date().isoformat()
    if len(ref) == 10 and ref[4:5] == "-" and ref[7:8] == "-":
        # Exclusive end_at date (e.g. Google all-day end_date) or inclusive start_at date
        if end_at and len(end_at.strip()) == 10:
            return end_at.strip() <= today_local_str
        return ref < today_local_str
    try:
        parsed = datetime.fromisoformat(ref.replace("Z", "+00:00").replace(" ", "T"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=local_tz)
        return parsed.astimezone(UTC) < now_utc
    except ValueError:
        return False


async def cleanup_past_pending_schedules(
    db: aiosqlite.Connection,
    now_utc: datetime | None = None,
) -> int:
    """Idempotently mark ended historical kind='schedule' pending items as done (no sync events)."""
    cur_now = now_utc or datetime.now(UTC)
    if cur_now.tzinfo is None:
        cur_now = cur_now.replace(tzinfo=UTC)

    tz_cur = await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
    tz_row = await tz_cur.fetchone()
    tz_name = str(tz_row["value"]).strip() if tz_row and tz_row["value"] else get_settings().wasat_timezone
    local_tz = _resolve_tz(tz_name)

    cur = await db.execute(
        """
        SELECT id, start_at, end_at, remind_at
        FROM schedule_items
        WHERE kind = 'schedule' AND status = 'pending'
        """
    )
    rows = await cur.fetchall()
    expired_ids = [
        int(r["id"])
        for r in rows
        if _is_schedule_ended(r["start_at"], r["end_at"], r["remind_at"], cur_now, local_tz)
    ]
    if not expired_ids:
        return 0

    placeholders = ", ".join("?" for _ in expired_ids)
    await db.execute(
        f"UPDATE schedule_items SET status = 'done' WHERE id IN ({placeholders})",
        expired_ids,
    )
    await db.commit()
    return len(expired_ids)


__all__ = [
    "cleanup_past_pending_schedules",
    "create_schedule_item",
    "delete_schedule_item",
    "get_schedule_item",
    "get_timeline_view",
    "list_schedule_items",
    "update_schedule_item",
]
