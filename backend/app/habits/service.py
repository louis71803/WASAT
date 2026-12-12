"""Business logic for habit CRUD, user-timezone check-ins, and streak calculation."""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.core.config import get_settings
from app.core.events import (
    HabitChangedEvent,
    HabitDeletedEvent,
    HabitLoggedEvent,
    event_bus,
)
from app.habits.schemas import (
    HabitCreate,
    HabitLogCreate,
    HabitLogResponse,
    HabitResponse,
    HabitUpdate,
)
from app.habits.streaks import compute_streaks

FALLBACK_OFFSETS: dict[str, int] = {
    "Asia/Taipei": 8,
    "Asia/Tokyo": 9,
    "UTC": 0,
    "Europe/Dublin": 0,
    "Europe/London": 0,
    "Europe/Berlin": 1,
    "America/New_York": -5,
}


async def get_user_local_today(
    db: aiosqlite.Connection,
    now_utc: datetime | None = None,
) -> date:
    """Resolve today's local date according to the user's configured IANA timezone."""
    cursor = await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
    row = await cursor.fetchone()
    tz_name = (str(row["value"]).strip() if row else "") or get_settings().wasat_timezone
    base_utc = now_utc or datetime.now(UTC)
    if base_utc.tzinfo is None:
        base_utc = base_utc.replace(tzinfo=UTC)
    try:
        return base_utc.astimezone(ZoneInfo(tz_name)).date()
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        hrs = FALLBACK_OFFSETS.get(tz_name, 8)
        return base_utc.astimezone(timezone(timedelta(hours=hrs))).date()


async def enrich_habit_row(
    db: aiosqlite.Connection,
    row: aiosqlite.Row,
    today: date,
) -> HabitResponse:
    habit_id = int(row["id"])
    today_iso = today.isoformat()

    log_cur = await db.execute(
        "SELECT id, log_date, count FROM habit_logs WHERE habit_id = ? ORDER BY id ASC",
        (habit_id,),
    )
    log_rows = await log_cur.fetchall()

    today_count = 0
    today_log_ids: list[int] = []
    daily_totals: dict[str, int] = defaultdict(int)

    for lr in log_rows:
        d_str = str(lr["log_date"])
        cnt = int(lr["count"])
        daily_totals[d_str] += cnt
        if d_str == today_iso:
            today_count += cnt
            today_log_ids.append(int(lr["id"]))

    active_dates: set[date] = set()
    for d_str, total in daily_totals.items():
        if total > 0:
            try:
                active_dates.add(date.fromisoformat(d_str))
            except ValueError:
                continue

    cur_streak, max_streak = compute_streaks(active_dates, today)
    row_dict = dict(row)
    raw_end = row_dict.get("end_date")
    return HabitResponse(
        id=habit_id,
        name=str(row["name"]),
        icon=str(row["icon"]),
        color=str(row["color"]),
        unit=str(row["unit"]),
        target_per_day=int(row["target_per_day"]),
        end_date=str(raw_end) if raw_end else None,
        archived=bool(row["archived"]),
        created_at=str(row["created_at"]),
        today_count=today_count,
        today_log_ids=today_log_ids,
        current_streak=cur_streak,
        longest_streak=max_streak,
    )


async def list_habits(
    db: aiosqlite.Connection,
    include_archived: bool = False,
    now_utc: datetime | None = None,
) -> list[HabitResponse]:
    """List habits with today's progress and streak metrics in the user's timezone."""
    today = await get_user_local_today(db, now_utc=now_utc)
    sql = "SELECT * FROM habits" if include_archived else "SELECT * FROM habits WHERE archived = 0"
    sql += " ORDER BY archived ASC, id ASC"
    cursor = await db.execute(sql)
    rows = await cursor.fetchall()
    return [await enrich_habit_row(db, r, today) for r in rows]


async def get_habit(
    db: aiosqlite.Connection,
    habit_id: int,
    now_utc: datetime | None = None,
) -> HabitResponse | None:
    """Fetch a single habit by ID with computed progress and streaks."""
    cursor = await db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,))
    row = await cursor.fetchone()
    if not row:
        return None
    today = await get_user_local_today(db, now_utc=now_utc)
    return await enrich_habit_row(db, row, today)


async def create_habit(db: aiosqlite.Connection, payload: HabitCreate) -> HabitResponse:
    """Create a new habit; raises ValueError if name already exists."""
    dup_cur = await db.execute(
        "SELECT id FROM habits WHERE lower(name) = lower(?)",
        (payload.name,),
    )
    if await dup_cur.fetchone():
        raise ValueError(f"Habit '{payload.name}' already exists.")

    ins = await db.execute(
        """
        INSERT INTO habits (name, icon, color, unit, target_per_day, end_date, archived, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, datetime('now'))
        """,
        (
            payload.name,
            payload.icon,
            payload.color,
            payload.unit,
            payload.target_per_day,
            payload.end_date,
        ),
    )
    await db.commit()
    new_id = ins.lastrowid or 1
    habit = await get_habit(db, new_id)
    assert habit is not None
    await event_bus.publish(HabitChangedEvent(habit_id=habit.id))
    return habit


async def update_habit(
    db: aiosqlite.Connection,
    habit_id: int,
    patch: HabitUpdate,
) -> HabitResponse | None:
    """Update fields of an existing habit (supports clearing end_date when passed in fields_set)."""
    existing = await get_habit(db, habit_id)
    if not existing:
        return None

    updates = patch.model_dump(exclude_none=True)
    if "end_date" in patch.model_fields_set and patch.end_date is None:
        updates["end_date"] = None
    if not updates:
        return existing

    if "name" in updates:
        dup_cur = await db.execute(
            "SELECT id FROM habits WHERE lower(name) = lower(?) AND id != ?",
            (updates["name"], habit_id),
        )
        if await dup_cur.fetchone():
            raise ValueError(f"Habit '{updates['name']}' already exists.")

    if "archived" in updates:
        updates["archived"] = 1 if updates["archived"] else 0

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    params = [*list(updates.values()), habit_id]
    await db.execute(f"UPDATE habits SET {set_clause} WHERE id = ?", params)
    await db.commit()
    updated = await get_habit(db, habit_id)
    if updated is not None:
        await event_bus.publish(HabitChangedEvent(habit_id=updated.id))
    return updated


async def delete_habit(db: aiosqlite.Connection, habit_id: int) -> bool:
    """Delete a habit and cascade-remove its logs."""
    cur = await db.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
    await db.commit()
    if cur.rowcount > 0:
        await event_bus.publish(HabitDeletedEvent(habit_id=habit_id))
        return True
    return False


async def log_habit_checkin(
    db: aiosqlite.Connection,
    habit_id: int,
    payload: HabitLogCreate,
    now_utc: datetime | None = None,
) -> HabitLogResponse | None:
    """Record a habit check-in in user's local timezone and publish HabitLoggedEvent."""
    habit_cur = await db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,))
    habit_row = await habit_cur.fetchone()
    if not habit_row:
        return None

    today = await get_user_local_today(db, now_utc=now_utc)
    target_date_str = payload.log_date or today.isoformat()

    ins = await db.execute(
        """
        INSERT INTO habit_logs (habit_id, log_date, count, note, created_at)
        VALUES (?, ?, ?, ?, datetime('now'))
        """,
        (habit_id, target_date_str, payload.count, payload.note.strip()),
    )
    await db.commit()
    log_id = ins.lastrowid or 1

    log_cur = await db.execute("SELECT * FROM habit_logs WHERE id = ?", (log_id,))
    log_row = await log_cur.fetchone()
    enriched = await enrich_habit_row(db, habit_row, today)

    await event_bus.publish(
        HabitLoggedEvent(
            habit_id=habit_id,
            habit_name=enriched.name,
            count=payload.count,
            today_total=enriched.today_count,
            target_per_day=enriched.target_per_day,
            current_streak=enriched.current_streak,
            note=payload.note.strip(),
        )
    )

    return HabitLogResponse(
        id=log_id,
        habit_id=habit_id,
        habit_name=enriched.name,
        log_date=target_date_str,
        count=payload.count,
        note=str(log_row["note"]) if log_row else payload.note.strip(),
        created_at=str(log_row["created_at"]) if log_row else "",
        today_total=enriched.today_count,
        target_per_day=enriched.target_per_day,
        current_streak=enriched.current_streak,
        longest_streak=enriched.longest_streak,
    )


async def delete_habit_log(db: aiosqlite.Connection, log_id: int) -> bool:
    """Undo/delete a specific habit check-in log entry."""
    cur = await db.execute("DELETE FROM habit_logs WHERE id = ?", (log_id,))
    await db.commit()
    return cur.rowcount > 0


def get_habits_heatmap(*args, **kwargs):
    from app.habits.heatmap import get_habits_heatmap as _ghh
    return _ghh(*args, **kwargs)


def compute_heatmap_level(*args, **kwargs):
    from app.habits.heatmap import compute_heatmap_level as _chl
    return _chl(*args, **kwargs)


__all__ = [
    "compute_heatmap_level",
    "compute_streaks",
    "create_habit",
    "delete_habit",
    "delete_habit_log",
    "get_habit",
    "get_habits_heatmap",
    "get_user_local_today",
    "list_habits",
    "log_habit_checkin",
    "update_habit",
]
