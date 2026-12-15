"""Scheduler CRUD business logic (timeline aggregation delegated to timeline.py)."""

from datetime import datetime, timedelta

import aiosqlite

from app.core.events import ScheduleChangedEvent, ScheduleDeletedEvent, event_bus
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
    cursor = await db.execute(
        """
        INSERT INTO schedule_items (kind, title, description, category, start_at, end_at, status, remind_at, max_delay_hours)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            item.kind,
            item.title,
            item.description,
            item.category,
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
        await event_bus.publish(ScheduleChangedEvent(item_id=created.id, kind=created.kind))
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
    """Update fields of an existing schedule item."""
    data = patch.model_dump(exclude_none=True)
    if not data:
        return await get_schedule_item(db, item_id)

    set_clauses = [f"{k} = ?" for k in data]
    params = [*list(data.values()), item_id]
    await db.execute(f"UPDATE schedule_items SET {', '.join(set_clauses)} WHERE id = ?", params)
    await db.commit()
    updated = await get_schedule_item(db, item_id)
    if updated is not None and emit_event:
        await event_bus.publish(ScheduleChangedEvent(item_id=updated.id, kind=updated.kind))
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


__all__ = [
    "create_schedule_item",
    "delete_schedule_item",
    "get_schedule_item",
    "get_timeline_view",
    "list_schedule_items",
    "update_schedule_item",
]
