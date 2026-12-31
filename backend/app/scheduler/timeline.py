"""Scheduler timeline aggregation and category duration statistics."""

from collections import defaultdict
from datetime import date, datetime, time, timedelta

import aiosqlite

from app.scheduler.schemas import (
    TimelineCategoryStat,
    TimelineEventItem,
    TimelineResponse,
)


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


def _compute_item_duration(
    kind: str,
    start_at: str | None,
    end_at: str | None,
) -> tuple[int, bool]:
    """Return (duration_min, is_all_day); zero out todo/reminder/all-day/missing-end durations."""
    clean_start = str(start_at).strip() if start_at else ""
    clean_end = str(end_at).strip() if end_at else ""
    is_date_only = (len(clean_start) == 10) or (len(clean_end) == 10)

    if kind in ("todo", "reminder"):
        return 0, is_date_only or not clean_start
    if is_date_only or not clean_start or not clean_end:
        return 0, True

    try:
        s = datetime.fromisoformat(clean_start)
        e = datetime.fromisoformat(clean_end)
        actual_min = max(0, int((e - s).total_seconds() // 60))
    except ValueError:
        return 0, False

    if actual_min >= 1430:
        return 0, True
    return actual_min, False


async def get_timeline_view(
    db: aiosqlite.Connection,
    view: str = "day",
    date_str: str | None = None,
) -> TimelineResponse:
    """Aggregate schedule_items and pomodoro_sessions into day/week/month timeline."""
    target_d = date.fromisoformat(date_str) if date_str else date.today()
    start_dt, end_dt = _compute_view_window(view, target_d)
    start_day_str = start_dt.date().isoformat()
    end_day_str = end_dt.date().isoformat()

    # 1. Fetch schedule items (compatible with YYYY-MM-DD, ISO-T, space-separated, and remind_at)
    sched_cursor = await db.execute(
        """
        SELECT s.id, s.kind, s.title, s.category, s.status, s.start_at, s.end_at, s.remind_at, s.created_at,
               GROUP_CONCAT(esl.provider) AS synced_providers_raw
        FROM schedule_items s
        LEFT JOIN external_sync_links esl
            ON esl.entity_type = 'schedule_item'
            AND esl.local_item_id = s.id
        WHERE substr(COALESCE(s.start_at, s.remind_at, s.created_at), 1, 10) BETWEEN ? AND ?
        GROUP BY s.id
        ORDER BY COALESCE(s.start_at, s.remind_at, s.created_at) ASC
        """,
        (start_day_str, end_day_str),
    )
    sched_rows = await sched_cursor.fetchall()

    # 2. Fetch pomodoro sessions in window
    pomo_cursor = await db.execute(
        """
        SELECT id, task_title, elapsed_sec, status, started_at, ended_at
        FROM pomodoro_sessions
        WHERE substr(started_at, 1, 10) BETWEEN ? AND ?
        ORDER BY started_at ASC
        """,
        (start_day_str, end_day_str),
    )
    pomo_rows = await pomo_cursor.fetchall()

    events: list[TimelineEventItem] = []
    cat_minutes: dict[str, int] = defaultdict(int)
    cat_counts: dict[str, int] = defaultdict(int)
    cat_title_durations: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    total_focus_min = 0
    completed_cnt = 0

    for r in sched_rows:
        kind = str(r["kind"])
        start_at = r["start_at"]
        end_at = r["end_at"]
        duration_min, is_all_day = _compute_item_duration(kind, start_at, end_at)

        cat = str(r["category"] or "general")
        title_str = str(r["title"])
        if duration_min > 0:
            cat_minutes[cat] += duration_min
            cat_title_durations[cat][title_str] += duration_min
        cat_counts[cat] += 1
        if r["status"] == "done":
            completed_cnt += 1

        raw_p = dict(r).get("synced_providers_raw")
        p_list = [p.strip() for p in raw_p.split(",") if p.strip()] if raw_p else []

        events.append(
            TimelineEventItem(
                id=int(r["id"]),
                source_type=kind,  # type: ignore[arg-type]
                title=title_str,
                category=cat,
                status=str(r["status"]),
                start_at=start_at or r["remind_at"] or r["created_at"],
                end_at=end_at,
                duration_min=duration_min,
                is_all_day=is_all_day,
                synced_providers=p_list,
            )
        )

    for p in pomo_rows:
        pomo_min = int(p["elapsed_sec"] // 60)
        pomo_title = str(p["task_title"])
        total_focus_min += pomo_min
        cat_minutes["focus"] += pomo_min
        cat_counts["focus"] += 1
        if pomo_min > 0:
            cat_title_durations["focus"][pomo_title] += pomo_min
        if p["status"] == "completed":
            completed_cnt += 1

        events.append(
            TimelineEventItem(
                id=int(p["id"]),
                source_type="pomodoro",
                title=pomo_title,
                category="focus",
                status=str(p["status"]),
                start_at=p["started_at"],
                end_at=p["ended_at"],
                duration_min=pomo_min,
                is_all_day=False,
            )
        )

    total_min = sum(cat_minutes.values()) or 1
    stats: list[TimelineCategoryStat] = []
    for k, v in sorted(cat_minutes.items(), key=lambda kv: kv[1], reverse=True):
        ranked_titles = [
            title
            for title, _dur in sorted(
                cat_title_durations[k].items(),
                key=lambda item: (-item[1], item[0]),
            )[:3]
        ]
        stats.append(
            TimelineCategoryStat(
                category=k,
                total_minutes=v,
                count=cat_counts[k],
                pct=min(100, int((v / total_min) * 100)),
                top_titles=ranked_titles,
            )
        )

    return TimelineResponse(
        view=view,  # type: ignore[arg-type]
        target_date=target_d.isoformat(),
        start_date=start_day_str,
        end_date=end_day_str,
        total_events=len(events),
        completed_events=completed_cnt,
        total_focus_minutes=total_focus_min,
        category_stats=stats,
        events=events,
    )
