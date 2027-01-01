"""Monthly system-correction audit aggregator (exercise, admin backlog, next deadlines, annual goals)."""

from __future__ import annotations

from datetime import date
from typing import Any

import aiosqlite
from app.reports.schemas import ReportHabitStat

EXERCISE_KEYWORDS = ("運動", "健身", "跑", "重訓", "瑜珈", "游泳", "散步", "騎車", "單車", "gym", "run", "workout")
ADMIN_CATEGORIES = ("留學與行政", "生活與日常", "general", "行政")


def _next_month_str(month_str: str) -> str:
    year, month = (int(p) for p in month_str.split("-"))
    return f"{year + 1}-01" if month == 12 else f"{year}-{month + 1:02d}"


def _is_exercise_habit(habit: ReportHabitStat) -> bool:
    hay = f"{habit.name} {habit.icon}".lower()
    return any(kw in hay for kw in EXERCISE_KEYWORDS)


async def aggregate_monthly_system_audit(
    db: aiosqlite.Connection,
    month_str: str,
    habits_stats: list[ReportHabitStat],
) -> dict[str, Any]:
    """Assemble read-only system audit data for monthly Review / Audit / Next Month workflow."""
    year = int(month_str.split("-")[0])
    next_m = _next_month_str(month_str)

    # 1. Exercise habits & health schedule sessions
    ex_habits = [h for h in habits_stats if _is_exercise_habit(h)]
    ex_avg_pct = (
        round(sum(h.completion_pct for h in ex_habits) / len(ex_habits), 1)
        if ex_habits
        else None
    )
    ex_sched_row = await (
        await db.execute(
            """
            SELECT COUNT(*) AS cnt FROM schedule_items
            WHERE status = 'done'
              AND category IN ('運動與健康', 'health')
              AND (start_at LIKE ? OR created_at LIKE ?)
            """,
            (f"{month_str}%", f"{month_str}%"),
        )
    ).fetchone()
    exercise_audit = {
        "habits": [
            {
                "habit_id": h.habit_id,
                "name": h.name,
                "icon": h.icon,
                "actual_count": h.actual_count,
                "target_count": h.target_count,
                "completion_pct": h.completion_pct,
            }
            for h in ex_habits
        ],
        "average_completion_pct": ex_avg_pct,
        "completed_health_schedules": int(ex_sched_row["cnt"]) if ex_sched_row else 0,
    }

    # 2. Pending admin / daily-life todos backlog
    ph = ",".join("?" for _ in ADMIN_CATEGORIES)
    admin_rows = await (
        await db.execute(
            f"""
            SELECT id, kind, title, category, start_at, remind_at, created_at
            FROM schedule_items
            WHERE status = 'pending'
              AND kind IN ('todo', 'reminder')
              AND category IN ({ph})
            ORDER BY COALESCE(remind_at, start_at, created_at) ASC
            LIMIT 15
            """,
            ADMIN_CATEGORIES,
        )
    ).fetchall()
    pending_admin_todos = [
        {
            "id": int(r["id"]),
            "kind": str(r["kind"]),
            "title": str(r["title"]),
            "category": str(r["category"]),
            "due_at": str(r["remind_at"] or r["start_at"] or ""),
        }
        for r in admin_rows
    ]

    # 3. Next month hard deadlines (events, reminders, due todos)
    next_rows = await (
        await db.execute(
            """
            SELECT id, kind, title, category, start_at, end_at, remind_at, status
            FROM schedule_items
            WHERE status != 'cancelled'
              AND (start_at LIKE ? OR remind_at LIKE ?)
            ORDER BY COALESCE(start_at, remind_at) ASC
            LIMIT 20
            """,
            (f"{next_m}%", f"{next_m}%"),
        )
    ).fetchall()
    next_month_deadlines = [
        {
            "id": int(r["id"]),
            "kind": str(r["kind"]),
            "title": str(r["title"]),
            "category": str(r["category"]),
            "at": str(r["start_at"] or r["remind_at"] or ""),
            "status": str(r["status"]),
        }
        for r in next_rows
    ]

    # 4. Current year's review_goals snapshot
    try:
        goal_rows = await (
            await db.execute(
                """
                SELECT id, target_year, title, category, goal_type, status, miss_reason,
                       reflection_note, check_in_date, linked_schedule_id, linked_habit_id
                FROM review_goals
                WHERE target_year = ?
                ORDER BY id ASC
                """,
                (year,),
            )
        ).fetchall()
    except aiosqlite.OperationalError:
        goal_rows = []
    annual_goals = [dict(r) for r in goal_rows]

    # 5. Best and lowest habit highlights
    sorted_h = sorted(habits_stats, key=lambda h: h.completion_pct, reverse=True)
    habit_highlights = {
        "strongest": sorted_h[0].model_dump() if sorted_h else None,
        "needs_attention": sorted_h[-1].model_dump() if len(sorted_h) > 1 else None,
    }

    return {
        "month": month_str,
        "next_month": next_m,
        "today_iso": date.today().isoformat(),
        "exercise": exercise_audit,
        "pending_admin_todos": pending_admin_todos,
        "next_month_deadlines": next_month_deadlines,
        "annual_goals": annual_goals,
        "habit_highlights": habit_highlights,
    }
