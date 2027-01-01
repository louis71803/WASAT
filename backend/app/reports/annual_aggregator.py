"""Read-only annual hard-metrics aggregator across Firefly, Pomodoro, Habits, Diary, and Schedules."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Any

import aiosqlite
from app.finance.firefly_reports import build_annual_financial_bundle
from app.reports.annual_memory_clues import (
    build_question_clues,
    load_pyramid_memory_context,
)

__all__ = ["aggregate_annual_bundle", "build_question_clues"]


def _quarter_of(iso_date: str) -> str:
    try:
        m = int(iso_date[5:7])
        return f"Q{(m - 1) // 3 + 1}"
    except (ValueError, IndexError):
        return "Q1"


def _compute_longest_streak(dates: set[date]) -> int:
    if not dates:
        return 0
    ordered = sorted(dates)
    longest = cur = 1
    for idx in range(1, len(ordered)):
        if ordered[idx] - ordered[idx - 1] == timedelta(days=1):
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 1
    return longest


def _schedule_minutes(start_at: str | None, end_at: str | None, kind: str) -> int:
    if kind != "schedule" or not start_at or not end_at:
        return 0
    if len(start_at.strip()) == 10 or len(end_at.strip()) == 10:
        return 0
    try:
        s = datetime.fromisoformat(start_at)
        e = datetime.fromisoformat(end_at)
        mins = int((e - s).total_seconds() // 60)
        return mins if 0 < mins < 1430 else 0
    except ValueError:
        return 0


async def _aggregate_hard_life_stats(
    db: aiosqlite.Connection,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    s_ts, e_ts = f"{start_date} 00:00:00", f"{end_date} 23:59:59"
    s_iso, e_iso = f"{start_date}T00:00:00", f"{end_date}T23:59:59"

    pomo_rows = await (
        await db.execute(
            """
            SELECT task_title, elapsed_sec FROM pomodoro_sessions
            WHERE (started_at BETWEEN ? AND ? OR started_at BETWEEN ? AND ?)
              AND status IN ('completed', 'done', 'running', 'stopped')
            """,
            (s_ts, e_ts, s_iso, e_iso),
        )
    ).fetchall()
    total_min = sum(int(r["elapsed_sec"]) for r in pomo_rows) // 60
    task_min: Counter[str] = Counter()
    for r in pomo_rows:
        task_min[str(r["task_title"]) or "專注任務"] += int(r["elapsed_sec"]) // 60

    log_rows = await (
        await db.execute(
            """
            SELECT hl.habit_id, hl.log_date, hl.count, h.name, h.icon
            FROM habit_logs hl
            JOIN habits h ON h.id = hl.habit_id
            WHERE hl.log_date BETWEEN ? AND ? AND hl.count > 0
            """,
            (start_date, end_date),
        )
    ).fetchall()
    all_dates: set[date] = set()
    habit_days: dict[int, set[date]] = defaultdict(set)
    habit_meta: dict[int, tuple[str, str]] = {}
    for r in log_rows:
        try:
            d = date.fromisoformat(str(r["log_date"])[:10])
        except ValueError:
            continue
        hid = int(r["habit_id"])
        all_dates.add(d)
        habit_days[hid].add(d)
        habit_meta[hid] = (str(r["name"]), str(r["icon"]))
    per_habit = sorted(
        [
            {
                "habit_id": hid,
                "name": habit_meta[hid][0],
                "icon": habit_meta[hid][1],
                "active_days": len(dset),
                "longest_streak": _compute_longest_streak(dset),
            }
            for hid, dset in habit_days.items()
        ],
        key=lambda x: x["active_days"],
        reverse=True,
    )

    diary_rows = await (
        await db.execute(
            """
            SELECT entry_date, title, mood, substr(content, 1, 140) AS snippet
            FROM diary_entries
            WHERE entry_date BETWEEN ? AND ?
            ORDER BY entry_date ASC
            """,
            (start_date, end_date),
        )
    ).fetchall()
    mood_counts: Counter[str] = Counter()
    diary_by_q: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in diary_rows:
        mood_counts[str(r["mood"] or "neutral")] += 1
        q = _quarter_of(str(r["entry_date"]))
        if len(diary_by_q[q]) < 4:
            diary_by_q[q].append(
                {
                    "date": str(r["entry_date"]),
                    "title": str(r["title"] or ""),
                    "mood": str(r["mood"] or "neutral"),
                    "snippet": str(r["snippet"] or ""),
                }
            )

    sched_rows = await (
        await db.execute(
            """
            SELECT kind, title, category, start_at, end_at, status
            FROM schedule_items
            WHERE status != 'cancelled'
              AND substr(COALESCE(start_at, remind_at, created_at), 1, 10) BETWEEN ? AND ?
            """,
            (start_date, end_date),
        )
    ).fetchall()
    cat_mins: Counter[str] = Counter()
    cat_cnts: Counter[str] = Counter()
    done_cnt = 0
    for r in sched_rows:
        cat = str(r["category"] or "general")
        cat_cnts[cat] += 1
        cat_mins[cat] += _schedule_minutes(r["start_at"], r["end_at"], str(r["kind"]))
        if str(r["status"]) == "done":
            done_cnt += 1
    total_cat_cnt = sum(cat_cnts.values())
    schedule_categories = [
        {
            "category": cat,
            "count": cnt,
            "minutes": cat_mins[cat],
            "pct": round((cnt / total_cat_cnt) * 100, 1) if total_cat_cnt > 0 else 0.0,
        }
        for cat, cnt in cat_cnts.most_common(8)
    ]

    return {
        "focus": {
            "total_sessions": len(pomo_rows),
            "total_minutes": total_min,
            "total_hours": round(total_min / 60, 1),
            "top_focus_tasks": [{"title": t, "minutes": m} for t, m in task_min.most_common(5)],
        },
        "habits": {
            "active_days": len(all_dates),
            "total_checkins": len(log_rows),
            "longest_streak": _compute_longest_streak(all_dates),
            "per_habit": per_habit[:10],
        },
        "diary": {
            "total_entries": len(diary_rows),
            "mood_counts": dict(mood_counts),
            "quarterly_samples": dict(diary_by_q),
        },
        "schedules": {
            "total_items": len(sched_rows),
            "completed_items": done_cnt,
            "categories": schedule_categories,
        },
    }


async def aggregate_annual_bundle(
    db: aiosqlite.Connection,
    year: int,
    start_date: str,
    end_date: str,
    *,
    bypass_cache: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, list[str]]]:
    """Assemble full annual hard stats, Firefly bundle, pyramid memory context, and 0-token clues."""
    finance_bundle = await build_annual_financial_bundle(
        db, year, start_date=start_date, end_date=end_date, bypass_cache=bypass_cache
    )
    life_stats = await _aggregate_hard_life_stats(db, start_date, end_date)
    stats = {
        "year": year,
        "start_date": start_date,
        "end_date": end_date,
        "finance": finance_bundle,
        **life_stats,
    }
    memory_ctx = await load_pyramid_memory_context(db, year, start_date, end_date)
    clues = build_question_clues(stats, memory_ctx)
    return stats, memory_ctx, clues
