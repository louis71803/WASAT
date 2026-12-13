"""Streak, local timezone helpers, and enrichment utilities for habits."""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.core.config import get_settings
from app.habits.schemas import HabitResponse
from app.habits.streaks import compute_streaks, compute_weekly_streaks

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

    row_dict = dict(row)
    raw_end = row_dict.get("end_date")
    freq_type = str(row_dict.get("frequency_type") or "daily")
    target_per_wk = row_dict.get("target_per_week")
    target_per_wk = int(target_per_wk) if target_per_wk is not None else None
    week_count = 0

    if freq_type == "weekly":
        target_wk = target_per_wk or 1
        cur_streak, max_streak, week_count = compute_weekly_streaks(active_dates, today, target_wk)
        streak_unit = "week"
    else:
        cur_streak, max_streak = compute_streaks(active_dates, today)
        streak_unit = "day"

    return HabitResponse(
        id=habit_id,
        name=str(row["name"]),
        icon=str(row["icon"]),
        color=str(row["color"]),
        unit=str(row["unit"]),
        target_per_day=int(row["target_per_day"]),
        frequency_type=freq_type,
        target_per_week=target_per_wk,
        week_count=week_count,
        streak_unit=streak_unit,
        end_date=str(raw_end) if raw_end else None,
        archived=bool(row["archived"]),
        created_at=str(row["created_at"]),
        today_count=today_count,
        today_log_ids=today_log_ids,
        current_streak=cur_streak,
        longest_streak=max_streak,
    )
