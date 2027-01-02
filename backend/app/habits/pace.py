"""Deterministic Python pace, total progress, and two-tier check-in calculations for habits."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(slots=True)
class HabitPaceSnapshot:
    """Computed deterministic progress and daily pace metrics for a single habit."""

    today_amount: float
    today_checked_in: bool
    today_goal_met: bool
    total_progress: float
    total_target: float | None
    progress_pct: float | None
    remaining_now: float | None
    suggested_today: int | None
    suggested_tomorrow: int | None
    estimated_finish_date: str | None
    is_total_completed: bool


def to_log_int_count(amount: float) -> int:
    """Convert a REAL entry amount into a safe INTEGER habit_logs.count (keeps >0 fractional values >=1)."""
    if amount <= 0:
        return 0
    return max(1, round(amount))


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw or not raw.strip():
        return None
    try:
        return date.fromisoformat(raw.strip()[:10])
    except ValueError:
        return None


def compute_habit_pace(
    *,
    initial_progress: float,
    entries_total: float,
    legacy_logs_total: float,
    today_amount: float,
    target_per_day: int,
    total_target: float | None,
    end_date: str | None,
    today: date,
) -> HabitPaceSnapshot:
    """Compute cumulative total progress, dynamic daily pace, ETA, and two-tier check-in status."""
    safe_init = max(0.0, float(initial_progress or 0.0))
    safe_today = max(0.0, round(float(today_amount or 0.0), 2))
    total_progress = round(safe_init + float(entries_total or 0.0) + float(legacy_logs_total or 0.0), 2)
    today_checked_in = safe_today > 0

    progress_pct: float | None = None
    remaining_now: float | None = None
    suggested_today: int | None = None
    suggested_tomorrow: int | None = None
    estimated_finish_date: str | None = None
    is_total_completed = False

    if total_target is not None and total_target > 0:
        safe_total_target = float(total_target)
        progress_pct = min(100.0, round((total_progress / safe_total_target) * 100.0, 1))
        is_total_completed = total_progress >= safe_total_target
        remaining_now = max(0.0, round(safe_total_target - total_progress, 2))

        if is_total_completed:
            suggested_today = 0
            suggested_tomorrow = 0
        else:
            end_d = _parse_iso_date(end_date)
            if end_d is not None:
                p_before_today = max(safe_init, round(total_progress - safe_today, 2))
                r_start = max(0.0, round(safe_total_target - p_before_today, 2))
                d_incl = max(1, (end_d - today).days + 1)
                suggested_today = math.ceil(r_start / d_incl) if r_start > 0 else 0
                d_next = max(1, (end_d - today).days)
                suggested_tomorrow = math.ceil(remaining_now / d_next) if remaining_now > 0 else 0
            elif target_per_day > 0:
                suggested_today = int(target_per_day)
                suggested_tomorrow = int(target_per_day)
                days_needed = math.ceil(remaining_now / float(target_per_day))
                estimated_finish_date = (today + timedelta(days=days_needed)).isoformat()

    effective_target = (
        suggested_today
        if (suggested_today is not None and suggested_today > 0)
        else max(1, int(target_per_day or 1))
    )
    today_goal_met = (
        True if (is_total_completed and today_checked_in) else (safe_today >= float(effective_target))
    )

    return HabitPaceSnapshot(
        today_amount=safe_today,
        today_checked_in=today_checked_in,
        today_goal_met=today_goal_met,
        total_progress=total_progress,
        total_target=round(float(total_target), 2) if (total_target is not None and total_target > 0) else None,
        progress_pct=progress_pct,
        remaining_now=remaining_now,
        suggested_today=suggested_today,
        suggested_tomorrow=suggested_tomorrow,
        estimated_finish_date=estimated_finish_date,
        is_total_completed=is_total_completed,
    )


__all__ = ["HabitPaceSnapshot", "compute_habit_pace", "to_log_int_count"]
