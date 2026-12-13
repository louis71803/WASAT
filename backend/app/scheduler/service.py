"""Scheduler and timeline business logic: CRUD, day/week/month aggregation, and statistics."""

from collections import defaultdict
from datetime import date, datetime, time, timedelta

import aiosqlite

from app.core.events import ScheduleChangedEvent, ScheduleDeletedEvent, event_bus
from app.scheduler.schemas import (
    ScheduleItemCreate,
    ScheduleItemResponse,
    ScheduleItemUpdate,
    TimelineCategoryStat,
    TimelineEventItem,
    TimelineResponse,
)


async def create_schedule_item(
    db: aiosqlite.Connection,
    item: ScheduleItemCreate,
    emit_event: bool = True,
) -> ScheduleItemResponse:
    """Insert a new schedule, todo, or reminder item into SQLite."""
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
            item.end_at,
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
        query += " AND (COALESCE(s.start_at, s.remind_at, s.created_at) >= ?)"
        params.append(start_date)
    if end_date:
        query += " AND (COALESCE(s.start_at, s.remind_at, s.created_at) <= ?)"
        params.append(f"{end_date}T23:59:59")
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


def _compute_view_window(view: str, target_d: date) -> tuple[datetime, datetime]:
    """Compute start and end datetimes for day, week, or month views."""
    if view == "day":
        return datetime.combine(target_d, time.min), datetime.combine(target_d, time.max)
    if view == "week":
        start_day = target_d - timedelta(days=target_d.weekday())
        return datetime.combine(start_day, time.min), datetime.combine(start_day + timedelta(days=6), time.max)
    # month
    start_day = target_d.replace(day=1)
    next_month = (start_day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return datetime.combine(start_day, time.min), datetime.combine(next_month - timedelta(days=1), time.max)


async def get_timeline_view(
    db: aiosqlite.Connection,
    view: str = "day",
    date_str: str | None = None,
) -> TimelineResponse:
    """Aggregate schedule_items and pomodoro_sessions into day/week/month timeline."""
    target_d = date.fromisoformat(date_str) if date_str else date.today()
    start_dt, end_dt = _compute_view_window(view, target_d)
    start_iso = start_dt.strftime("%Y-%m-%d %H:%M:%S")
    end_iso = end_dt.strftime("%Y-%m-%d %H:%M:%S")
    start_t_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%S")
    end_t_iso = end_dt.strftime("%Y-%m-%dT%H:%M:%S")

    # 1. Fetch schedule items (match both ' ' and 'T' separated timestamps)
    sched_cursor = await db.execute(
        """
        SELECT s.id, s.kind, s.title, s.category, s.status, s.start_at, s.end_at, s.created_at,
               GROUP_CONCAT(esl.provider) AS synced_providers_raw
        FROM schedule_items s
        LEFT JOIN external_sync_links esl
            ON esl.entity_type = 'schedule_item'
            AND esl.local_item_id = s.id
        WHERE (s.start_at BETWEEN ? AND ? OR s.start_at BETWEEN ? AND ?)
           OR (s.start_at IS NULL AND (s.created_at BETWEEN ? AND ? OR s.created_at BETWEEN ? AND ?))
        GROUP BY s.id
        ORDER BY COALESCE(s.start_at, s.created_at) ASC
        """,
        (start_iso, end_iso, start_t_iso, end_t_iso, start_iso, end_iso, start_t_iso, end_t_iso),
    )
    sched_rows = await sched_cursor.fetchall()

    # 2. Fetch completed pomodoro sessions
    pomo_cursor = await db.execute(
        """
        SELECT id, task_title, elapsed_sec, status, started_at, ended_at
        FROM pomodoro_sessions
        WHERE (started_at BETWEEN ? AND ? OR started_at BETWEEN ? AND ?)
        ORDER BY started_at ASC
        """,
        (start_iso, end_iso, start_t_iso, end_t_iso),
    )
    pomo_rows = await pomo_cursor.fetchall()

    events: list[TimelineEventItem] = []
    cat_minutes: dict[str, int] = defaultdict(int)
    cat_counts: dict[str, int] = defaultdict(int)
    total_focus_min = 0
    completed_cnt = 0

    for r in sched_rows:
        duration_min = 30
        if r["start_at"] and r["end_at"]:
            try:
                s, e = datetime.fromisoformat(r["start_at"]), datetime.fromisoformat(r["end_at"])
                duration_min = max(0, int((e - s).total_seconds() // 60))
            except ValueError:
                pass

        cat = r["category"] or "general"
        cat_minutes[cat] += duration_min
        cat_counts[cat] += 1
        if r["status"] == "done":
            completed_cnt += 1

        raw_p = dict(r).get("synced_providers_raw")
        p_list = [p.strip() for p in raw_p.split(",") if p.strip()] if raw_p else []

        events.append(
            TimelineEventItem(
                id=r["id"],
                source_type=r["kind"],
                title=r["title"],
                category=cat,
                status=r["status"],
                start_at=r["start_at"] or r["created_at"],
                end_at=r["end_at"],
                duration_min=duration_min,
                synced_providers=p_list,
            )
        )

    for p in pomo_rows:
        pomo_min = int(p["elapsed_sec"] // 60)
        total_focus_min += pomo_min
        cat_minutes["focus"] += pomo_min
        cat_counts["focus"] += 1
        if p["status"] == "completed":
            completed_cnt += 1

        events.append(
            TimelineEventItem(
                id=p["id"],
                source_type="pomodoro",
                title=p["task_title"],
                category="focus",
                status=p["status"],
                start_at=p["started_at"],
                end_at=p["ended_at"],
                duration_min=pomo_min,
            )
        )

    total_min = sum(cat_minutes.values()) or 1
    stats: list[TimelineCategoryStat] = [
        TimelineCategoryStat(
            category=k,
            total_minutes=v,
            count=cat_counts[k],
            pct=min(100, int((v / total_min) * 100)),
        )
        for k, v in sorted(cat_minutes.items(), key=lambda kv: kv[1], reverse=True)
    ]

    return TimelineResponse(
        view=view,  # type: ignore[arg-type]
        target_date=target_d.isoformat(),
        start_date=start_dt.date().isoformat(),
        end_date=end_dt.date().isoformat(),
        total_events=len(events),
        completed_events=completed_cnt,
        total_focus_minutes=total_focus_min,
        category_stats=stats,
        events=events,
    )
