"""Streak and ISO week calculations for daily and weekly habits."""

from collections import defaultdict
from datetime import date, timedelta


def compute_streaks(active_dates: set[date], today: date) -> tuple[int, int]:
    """Compute (current_streak, longest_streak) in days from a set of dates with count > 0."""
    if not active_dates:
        return 0, 0

    sorted_dates = sorted(active_dates)
    longest = 1
    run = 1
    for i in range(1, len(sorted_dates)):
        if (sorted_dates[i] - sorted_dates[i - 1]).days == 1:
            run += 1
            longest = max(longest, run)
        else:
            run = 1

    anchor: date | None = None
    if today in active_dates:
        anchor = today
    elif (today - timedelta(days=1)) in active_dates:
        anchor = today - timedelta(days=1)

    if anchor is None:
        return 0, longest

    current = 0
    cursor_d = anchor
    while cursor_d in active_dates:
        current += 1
        cursor_d -= timedelta(days=1)

    return current, max(longest, current)


def compute_weekly_streaks(
    active_dates: set[date],
    today: date,
    target_per_week: int,
) -> tuple[int, int, int]:
    """Compute (current_streak, longest_streak, this_week_count) in ISO weeks (Mon-Sun).

    - this_week_count: number of active days logged in the current ISO week.
    - An in-progress week does not break the streak if target isn't met yet;
      it maintains last week's streak or adds +1 if already met this week.
    """
    if target_per_week <= 0:
        target_per_week = 1

    # Group active dates by ISO (year, week)
    week_counts: dict[tuple[int, int], int] = defaultdict(int)
    for d in active_dates:
        iso_year, iso_week, _ = d.isocalendar()
        week_counts[(iso_year, iso_week)] += 1

    current_iso = today.isocalendar()
    current_yw = (current_iso.year, current_iso.week)
    this_week_count = week_counts.get(current_yw, 0)

    # Determine successful weeks (meeting target_per_week)
    successful_weeks = {yw for yw, cnt in week_counts.items() if cnt >= target_per_week}

    # Helper: get Monday of an ISO year/week
    def get_monday(yw: tuple[int, int]) -> date:
        return date.fromisocalendar(yw[0], yw[1], 1)

    # Calculate longest streak across all past & present weeks
    all_mondays = sorted({get_monday(yw) for yw in successful_weeks})
    longest = 0
    if all_mondays:
        longest = 1
        run = 1
        for i in range(1, len(all_mondays)):
            if (all_mondays[i] - all_mondays[i - 1]).days == 7:
                run += 1
                longest = max(longest, run)
            else:
                run = 1

    # Current streak calculation:
    # Anchor week is current week if met, or previous week (today's monday - 7 days)
    this_monday = get_monday(current_yw)
    last_monday = this_monday - timedelta(days=7)
    last_yw = (last_monday.isocalendar().year, last_monday.isocalendar().week)

    current_streak = 0
    if current_yw in successful_weeks:
        # Met this week: count backwards starting from this week
        cursor_monday = this_monday
        while True:
            c_yw = (cursor_monday.isocalendar().year, cursor_monday.isocalendar().week)
            if c_yw in successful_weeks:
                current_streak += 1
                cursor_monday -= timedelta(days=7)
            else:
                break
    elif last_yw in successful_weeks:
        # Not yet met this week, but met last week: maintain streak from last week!
        cursor_monday = last_monday
        while True:
            c_yw = (cursor_monday.isocalendar().year, cursor_monday.isocalendar().week)
            if c_yw in successful_weeks:
                current_streak += 1
                cursor_monday -= timedelta(days=7)
            else:
                break
    else:
        current_streak = 0

    return current_streak, max(longest, current_streak), this_week_count
