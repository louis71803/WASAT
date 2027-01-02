"""Streak, local timezone helpers, and finite-target pace enrichment utilities for habits."""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.core.config import get_settings
from app.habits.pace import compute_habit_pace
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
    """Hydrate a habits DB row with streaks, two-tier today status, and dynamic finite pace."""
    habit_id = int(row["id"])
    today_iso = today.isoformat()

    log_rows = await (
        await db.execute(
            "SELECT id, log_date, count FROM habit_logs WHERE habit_id = ? ORDER BY id ASC",
            (habit_id,),
        )
    ).fetchall()
    try:
        entry_rows = await (
            await db.execute(
                "SELECT id, habit_log_id, log_date, amount FROM habit_entries WHERE habit_id = ? ORDER BY id ASC",
                (habit_id,),
            )
        ).fetchall()
    except aiosqlite.OperationalError:
        entry_rows = []

    linked_log_ids = {int(er["habit_log_id"]) for er in entry_rows if er["habit_log_id"] is not None}
    today_count = 0
    today_log_ids: list[int] = []
    daily_totals: dict[str, int] = defaultdict(int)
    legacy_logs_total = 0.0
    today_legacy_amount = 0.0

    for lr in log_rows:
        lid = int(lr["id"])
        d_str = str(lr["log_date"])
        cnt = int(lr["count"])
        daily_totals[d_str] += cnt
        if d_str == today_iso:
            today_count += cnt
            today_log_ids.append(lid)
        if lid not in linked_log_ids:
            legacy_logs_total += float(cnt)
            if d_str == today_iso:
                today_legacy_amount += float(cnt)

    entries_total = 0.0
    today_entries_amount = 0.0
    for er in entry_rows:
        amt = float(er["amount"] or 0.0)
        entries_total += amt
        if str(er["log_date"]) == today_iso:
            today_entries_amount += amt

    active_dates: set[date] = set()
    for d_str, total in daily_totals.items():
        if total > 0:
            try:
                active_dates.add(date.fromisoformat(d_str))
            except ValueError:
                continue

    row_dict = dict(row)
    raw_end = row_dict.get("end_date")
    end_date_str = str(raw_end) if raw_end else None
    freq_type = str(row_dict.get("frequency_type") or "daily")
    target_per_wk = row_dict.get("target_per_week")
    target_per_wk = int(target_per_wk) if target_per_wk is not None else None
    target_per_day = int(row_dict["target_per_day"])
    raw_total_target = row_dict.get("total_target")
    total_target = float(raw_total_target) if raw_total_target is not None else None
    initial_progress = float(row_dict.get("initial_progress") or 0.0)
    log_schema_hint = str(row_dict.get("log_schema_hint") or "general")
    completed_at = str(row_dict["completed_at"]) if row_dict.get("completed_at") else None
    week_count = 0

    if freq_type == "weekly":
        target_wk = target_per_wk or 1
        cur_streak, max_streak, week_count = compute_weekly_streaks(active_dates, today, target_wk)
        streak_unit = "week"
    else:
        cur_streak, max_streak = compute_streaks(active_dates, today)
        streak_unit = "day"

    pace = compute_habit_pace(
        initial_progress=initial_progress,
        entries_total=entries_total,
        legacy_logs_total=legacy_logs_total,
        today_amount=today_entries_amount + today_legacy_amount,
        target_per_day=target_per_day,
        total_target=total_target,
        end_date=end_date_str,
        today=today,
    )

    return HabitResponse(
        id=habit_id,
        name=str(row_dict["name"]),
        icon=str(row_dict["icon"]),
        color=str(row_dict["color"]),
        unit=str(row_dict["unit"]),
        target_per_day=target_per_day,
        frequency_type=freq_type,
        target_per_week=target_per_wk,
        week_count=week_count,
        streak_unit=streak_unit,
        end_date=end_date_str,
        archived=bool(row_dict["archived"]),
        created_at=str(row_dict["created_at"]),
        log_schema_hint=log_schema_hint,
        total_target=pace.total_target,
        initial_progress=round(initial_progress, 2),
        completed_at=completed_at,
        today_count=today_count,
        today_amount=pace.today_amount,
        today_checked_in=pace.today_checked_in,
        today_goal_met=pace.today_goal_met,
        today_log_ids=today_log_ids,
        current_streak=cur_streak,
        longest_streak=max_streak,
        total_progress=pace.total_progress,
        progress_pct=pace.progress_pct,
        suggested_today=pace.suggested_today,
        suggested_tomorrow=pace.suggested_tomorrow,
        estimated_finish_date=pace.estimated_finish_date,
        is_total_completed=pace.is_total_completed,
    )
