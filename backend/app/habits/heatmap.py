"""GitHub-style 365-day contribution heatmap aggregation for habits."""

from collections import defaultdict
from datetime import date, datetime, timedelta

import aiosqlite

from app.habits.schemas import (
    HeatmapDayCell,
    HeatmapDetailItem,
    HeatmapResponse,
)
from app.habits.service import get_user_local_today
from app.habits.streaks import compute_streaks


def compute_heatmap_level(count: int, target: int) -> int:
    """Map daily check-in count into GitHub contribution intensity levels 0..4."""
    if count <= 0:
        return 0
    safe_target = max(1, target)
    if safe_target == 1:
        if count == 1:
            return 2
        if count == 2:
            return 3
        return 4
    ratio = count / safe_target
    if ratio < 0.5:
        return 1
    if ratio < 1.0:
        return 2
    if ratio < 1.5:
        return 3
    return 4


async def get_habits_heatmap(
    db: aiosqlite.Connection,
    days: int = 365,
    habit_id: int | None = None,
    now_utc: datetime | None = None,
) -> HeatmapResponse:
    """Build trailing N-day GitHub-style contribution heatmap cells (levels 0..4)."""
    today = await get_user_local_today(db, now_utc=now_utc)
    start_d = today - timedelta(days=max(1, days) - 1)
    start_iso = start_d.isoformat()
    end_iso = today.isoformat()

    if habit_id is not None:
        h_cur = await db.execute("SELECT * FROM habits WHERE id = ?", (habit_id,))
    else:
        h_cur = await db.execute("SELECT * FROM habits WHERE archived = 0")
    habit_rows = await h_cur.fetchall()
    habit_map = {int(r["id"]): r for r in habit_rows}
    daily_target_sum = sum(int(r["target_per_day"]) for r in habit_rows) or 1

    if habit_id is not None:
        l_cur = await db.execute(
            """
            SELECT habit_id, log_date, SUM(count) AS total_cnt
            FROM habit_logs
            WHERE habit_id = ? AND log_date BETWEEN ? AND ?
            GROUP BY habit_id, log_date
            """,
            (habit_id, start_iso, end_iso),
        )
    else:
        l_cur = await db.execute(
            """
            SELECT hl.habit_id, hl.log_date, SUM(hl.count) AS total_cnt
            FROM habit_logs hl
            JOIN habits h ON h.id = hl.habit_id
            WHERE h.archived = 0 AND hl.log_date BETWEEN ? AND ?
            GROUP BY hl.habit_id, hl.log_date
            """,
            (start_iso, end_iso),
        )
    agg_rows = await l_cur.fetchall()

    by_date: dict[str, list[HeatmapDetailItem]] = defaultdict(list)
    date_totals: dict[str, int] = defaultdict(int)

    for ar in agg_rows:
        hid = int(ar["habit_id"])
        d_str = str(ar["log_date"])
        cnt = int(ar["total_cnt"])
        if cnt <= 0 or hid not in habit_map:
            continue
        h_info = habit_map[hid]
        date_totals[d_str] += cnt
        by_date[d_str].append(
            HeatmapDetailItem(
                habit_id=hid,
                habit_name=str(h_info["name"]),
                icon=str(h_info["icon"]),
                color=str(h_info["color"]),
                count=cnt,
                unit=str(h_info["unit"]),
            )
        )

    cells: list[HeatmapDayCell] = []
    active_dates: set[date] = set()
    total_logs = 0

    for offset in range((today - start_d).days + 1):
        cur_d = start_d + timedelta(days=offset)
        cur_iso = cur_d.isoformat()
        cnt = date_totals.get(cur_iso, 0)
        if cnt > 0:
            active_dates.add(cur_d)
            total_logs += cnt
        lvl = compute_heatmap_level(cnt, daily_target_sum)
        cells.append(
            HeatmapDayCell(
                date=cur_iso,
                count=cnt,
                level=lvl,
                details=by_date.get(cur_iso, []),
            )
        )

    _, max_streak = compute_streaks(active_dates, today)
    return HeatmapResponse(
        days=days,
        start_date=start_iso,
        end_date=end_iso,
        habit_id=habit_id,
        total_logs=total_logs,
        active_days=len(active_dates),
        max_streak=max_streak,
        cells=cells,
    )
