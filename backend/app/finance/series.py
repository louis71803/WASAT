"""Timezone-aware monthly daily/cumulative spending series builder for finance summary."""

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.finance.schemas import DailySpendPoint

DEFAULT_TIMEZONE = "Asia/Taipei"


def _load_tz(tz_name: str) -> tzinfo:
    """Resolve an IANA timezone name with safe UTC+8 fallback when tzdata is unavailable."""
    cleaned = (tz_name or DEFAULT_TIMEZONE).strip() or DEFAULT_TIMEZONE
    try:
        return ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        try:
            return ZoneInfo(DEFAULT_TIMEZONE)
        except (ZoneInfoNotFoundError, KeyError, ValueError):
            return timezone(timedelta(hours=8))


async def get_user_timezone(db: aiosqlite.Connection) -> str:
    """Read configured user IANA timezone from app_settings (defaults to Asia/Taipei)."""
    cursor = await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
    row = await cursor.fetchone()
    if row and row["value"]:
        return str(row["value"]).strip() or DEFAULT_TIMEZONE
    return DEFAULT_TIMEZONE


def resolve_local_today(tz_name: str) -> date:
    """Return today's calendar date in the user's configured timezone."""
    return datetime.now(_load_tz(tz_name)).date()


def _parse_split_local_date(raw_date: Any, target_tz: tzinfo) -> date | None:
    """Extract a local calendar date from a Firefly ISO date or timestamp string."""
    text = str(raw_date or "").strip()
    if not text:
        return None
    if len(text) == 10:
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    normalized = f"{text[:-1]}+00:00" if text.endswith("Z") else text
    try:
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is not None:
            return parsed.astimezone(target_tz).date()
        return parsed.date()
    except ValueError:
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None


def build_daily_series(
    month_splits: list[dict[str, Any]],
    today_local: date,
    tz_name: str = DEFAULT_TIMEZONE,
) -> list[DailySpendPoint]:
    """Aggregate currency-filtered expense splits into a full-month daily & cumulative series."""
    target_tz = _load_tz(tz_name)
    days_in_month = calendar.monthrange(today_local.year, today_local.month)[1]

    daily_totals: dict[int, float] = defaultdict(float)
    daily_counts: dict[int, int] = defaultdict(int)

    for split in month_splits:
        try:
            amt = abs(float(split.get("amount", 0.0)))
        except (TypeError, ValueError):
            amt = 0.0
        if amt <= 0:
            continue
        split_day = _parse_split_local_date(split.get("date"), target_tz)
        if split_day is None:
            continue
        if (
            split_day.year != today_local.year
            or split_day.month != today_local.month
            or split_day.day > today_local.day
        ):
            continue
        daily_totals[split_day.day] += amt
        daily_counts[split_day.day] += 1

    series: list[DailySpendPoint] = []
    cumulative = 0.0
    for day_num in range(1, days_in_month + 1):
        iso_date = date(today_local.year, today_local.month, day_num).isoformat()
        if day_num > today_local.day:
            series.append(
                DailySpendPoint(
                    date=iso_date,
                    day=day_num,
                    daily_spent=0.0,
                    cumulative_spent=None,
                    tx_count=0,
                    is_future=True,
                )
            )
        else:
            day_spent = round(daily_totals.get(day_num, 0.0), 2)
            cumulative = round(cumulative + day_spent, 2)
            series.append(
                DailySpendPoint(
                    date=iso_date,
                    day=day_num,
                    daily_spent=day_spent,
                    cumulative_spent=cumulative,
                    tx_count=daily_counts.get(day_num, 0),
                    is_future=False,
                )
            )
    return series
