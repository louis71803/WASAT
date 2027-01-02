"""Agent habit tracking tools (create_habit, list_habits, log_habit, and get_habit_history)."""

from __future__ import annotations

from typing import Any, Literal

import aiosqlite

from app.agent.habit_schemas import (
    CREATE_HABIT_SCHEMA,
    GET_HABIT_HISTORY_SCHEMA,
    LIST_HABITS_SCHEMA,
    LOG_HABIT_SCHEMA,
)
from app.habits.entries_schemas import HabitEntryCreate
from app.habits.entries_service import create_habit_entry, list_habit_entries
from app.habits.pace import to_log_int_count
from app.habits.schemas import HabitCreate, HabitResponse
from app.habits.service import create_habit, list_habits

__all__ = [
    "CREATE_HABIT_SCHEMA",
    "GET_HABIT_HISTORY_SCHEMA",
    "LIST_HABITS_SCHEMA",
    "LOG_HABIT_SCHEMA",
    "execute_create_habit",
    "execute_get_habit_history",
    "execute_list_habits",
    "execute_log_habit",
]


def _fuzzy_match_habit(habits: list[HabitResponse], query: str) -> HabitResponse | None:
    q_lower = query.strip().lower()
    if not q_lower:
        return None
    for h in habits:
        if h.name.lower() == q_lower:
            return h
    for h in habits:
        h_lower = h.name.lower()
        if q_lower in h_lower or h_lower in q_lower:
            return h
    return None


async def execute_create_habit(
    db: aiosqlite.Connection,
    *,
    name: str,
    target_per_day: int = 1,
    frequency_type: str = "daily",
    target_per_week: int | None = None,
    unit: str = "次",
    icon: str = "✨",
    color: str = "#22C55E",
    end_date: str | None = None,
    log_schema_hint: str = "general",
    total_target: float | None = None,
    initial_progress: float = 0.0,
) -> dict[str, Any]:
    """Create a new habit or return friendly conflict message if already exists."""
    clean_name = name.strip()
    if not clean_name:
        return {"status": "error", "message": "習慣名稱不可為空。"}

    valid_hints = {"general", "reading", "workout", "study", "custom"}
    safe_hint = log_schema_hint if log_schema_hint in valid_hints else "general"
    try:
        habit = await create_habit(
            db,
            HabitCreate(
                name=clean_name,
                target_per_day=max(1, int(target_per_day)),
                frequency_type="weekly" if frequency_type == "weekly" else "daily",
                target_per_week=max(1, min(7, int(target_per_week))) if target_per_week else None,
                unit=unit.strip() or "次",
                icon=icon.strip() or "✨",
                color=color.strip() or "#22C55E",
                end_date=end_date.strip() if end_date and end_date.strip() else None,
                log_schema_hint=safe_hint,  # type: ignore[arg-type]
                total_target=float(total_target) if total_target is not None and float(total_target) > 0 else None,
                initial_progress=max(0.0, float(initial_progress or 0.0)),
            ),
        )
        msg_target = (
            f"總目標 {habit.total_target:g} {habit.unit}"
            if habit.total_target
            else (
                f"每週目標 {habit.target_per_week or 1} 天"
                if habit.frequency_type == "weekly"
                else f"每日目標 {habit.target_per_day} {habit.unit}"
            )
        )
        return {
            "status": "created",
            "habit": habit.model_dump(),
            "message": f"成功建立習慣「{habit.icon} {habit.name}」（{msg_target}）！",
        }
    except ValueError as exc:
        return {
            "status": "exists",
            "message": f"習慣「{clean_name}」已存在，無需重複建立。您可以直接打卡！",
            "error": str(exc),
        }


async def execute_list_habits(db: aiosqlite.Connection) -> dict[str, Any]:
    """Return active habits along with today's amount, streak, and finite-target pace."""
    habits = await list_habits(db, include_archived=False)
    return {
        "habits": [
            {
                "id": h.id,
                "name": h.name,
                "icon": h.icon,
                "unit": h.unit,
                "frequency_type": h.frequency_type,
                "target_per_day": h.target_per_day,
                "target_per_week": h.target_per_week,
                "week_count": h.week_count,
                "streak_unit": h.streak_unit,
                "end_date": h.end_date,
                "today_count": h.today_count,
                "today_amount": h.today_amount,
                "today_checked_in": h.today_checked_in,
                "today_goal_met": h.today_goal_met,
                "current_streak": h.current_streak,
                "longest_streak": h.longest_streak,
                "total_progress": h.total_progress,
                "total_target": h.total_target,
                "progress_pct": h.progress_pct,
                "suggested_today": h.suggested_today,
                "suggested_tomorrow": h.suggested_tomorrow,
                "estimated_finish_date": h.estimated_finish_date,
                "is_total_completed": h.is_total_completed,
            }
            for h in habits
        ]
    }


async def execute_log_habit(
    db: aiosqlite.Connection,
    *,
    habit_name: str,
    count: int | None = None,
    amount: float | None = None,
    progress_to: float | None = None,
    note: str = "",
    summary: str = "",
    content_md: str = "",
    metrics: dict[str, Any] | None = None,
    tags: list[str] | None = None,
    source: Literal["web", "chat", "discord"] = "chat",
) -> dict[str, Any]:
    """Fuzzy-match an active habit and log a 1:1 synced habit_entries + habit_logs record."""
    query = habit_name.strip()
    habits = await list_habits(db, include_archived=False)
    if not habits:
        return {
            "status": "not_found",
            "message": "目前尚未建立任何追蹤習慣，請先至「習慣追蹤」頁面新增習慣。",
            "available_habits": [],
        }
    matched = _fuzzy_match_habit(habits, query)
    if matched is None:
        return {
            "status": "not_found",
            "message": f"找不到名為「{query}」的習慣。請從既有習慣中選擇，不會自動建立重複習慣。",
            "available_habits": [f"{h.icon} {h.name} ({h.unit})" for h in habits],
        }

    eff_summary = (summary or note or "").strip()
    eff_amount: float | None
    if progress_to is not None:
        eff_amount = None
    elif amount is not None:
        eff_amount = max(0.0, float(amount))
    elif count is not None:
        eff_amount = max(1.0, float(count))
    else:
        eff_amount = 1.0

    safe_metrics = metrics if isinstance(metrics, dict) else {}
    safe_tags = [str(t) for t in tags] if isinstance(tags, list) else []

    try:
        res = await create_habit_entry(
            db,
            matched.id,
            HabitEntryCreate(
                amount=eff_amount,
                progress_to=float(progress_to) if progress_to is not None else None,
                summary=eff_summary,
                content_md=(content_md or "").strip(),
                metrics=safe_metrics,
                tags=safe_tags,
                source=source,
            ),
        )
    except ValueError as exc:
        return {"status": "error", "error": str(exc), "message": str(exc)}

    if res is None:
        return {"status": "error", "error": f"Failed to log habit '{matched.name}'."}

    h = res.habit
    return {
        "status": "logged",
        "amount_logged": res.amount_logged,
        "unit": h.unit,
        "summary": res.entry.summary,
        "total_progress": h.total_progress,
        "total_target": h.total_target,
        "progress_pct": h.progress_pct,
        "suggested_today": h.suggested_today,
        "suggested_tomorrow": h.suggested_tomorrow,
        "estimated_finish_date": h.estimated_finish_date,
        "is_total_completed": h.is_total_completed,
        "entry": res.entry.model_dump(),
        "log": {
            "id": res.entry.habit_log_id or res.entry.id,
            "habit_id": h.id,
            "habit_name": h.name,
            "log_date": res.entry.log_date,
            "count": to_log_int_count(res.amount_logged),
            "amount": res.amount_logged,
            "note": res.entry.summary,
            "created_at": res.entry.created_at,
            "today_total": h.today_count,
            "today_amount": h.today_amount,
            "target_per_day": h.target_per_day,
            "current_streak": h.current_streak,
            "longest_streak": h.longest_streak,
        },
    }


async def execute_get_habit_history(
    db: aiosqlite.Connection,
    *,
    habit_name: str,
    days: int = 14,
    keyword: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Query recent habit_entries notes, metrics, and progress for a habit (including archived)."""
    habits = await list_habits(db, include_archived=True)
    matched = _fuzzy_match_habit(habits, habit_name)
    if matched is None:
        return {
            "status": "not_found",
            "message": f"找不到名為「{habit_name.strip()}」的習慣。",
            "available_habits": [h.name for h in habits],
        }

    safe_days = max(1, min(3650, int(days or 14)))
    safe_limit = max(1, min(30, int(limit or 10)))
    entries = await list_habit_entries(
        db, matched.id, keyword=keyword, days=safe_days, limit=safe_limit
    )
    return {
        "status": "ok",
        "habit": {
            "id": matched.id,
            "name": matched.name,
            "unit": matched.unit,
            "archived": matched.archived,
            "total_progress": matched.total_progress,
            "total_target": matched.total_target,
            "progress_pct": matched.progress_pct,
            "suggested_today": matched.suggested_today,
            "suggested_tomorrow": matched.suggested_tomorrow,
            "current_streak": matched.current_streak,
        },
        "count": len(entries),
        "entries": [
            {
                "id": e.id,
                "log_date": e.log_date,
                "amount": e.amount,
                "summary": e.summary,
                "content_md": e.content_md[:600],
                "metrics": e.metrics,
                "tags": e.tags,
            }
            for e in entries
        ],
    }
