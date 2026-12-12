"""Streak and date calculations for habits."""

from datetime import date, timedelta


def compute_streaks(active_dates: set[date], today: date) -> tuple[int, int]:
    """Compute (current_streak, longest_streak) from a set of dates with count > 0."""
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
