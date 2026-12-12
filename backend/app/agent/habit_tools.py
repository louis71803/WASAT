"""Agent habit tracking tools (list_habits and log_habit with fuzzy matching)."""

from typing import Any

import aiosqlite

from app.habits.schemas import HabitLogCreate
from app.habits.service import list_habits, log_habit_checkin

LIST_HABITS_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "list_habits",
        "description": "List the user's active tracked habits along with today's progress and current streak.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}

LOG_HABIT_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "log_habit",
        "description": (
            "Log a habit check-in by matching an existing habit name (case-insensitive / substring match). "
            "Never creates duplicate habits if the habit does not exist."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "habit_name": {
                    "type": "string",
                    "description": "Name or keyword of the tracked habit (e.g. '健身', '閱讀', 'Workout')",
                },
                "count": {
                    "type": "integer",
                    "description": "Check-in count or units completed (default 1, >= 1)",
                },
                "note": {
                    "type": "string",
                    "description": "Optional short note about the session",
                },
            },
            "required": ["habit_name"],
        },
    },
}


async def execute_list_habits(db: aiosqlite.Connection) -> dict[str, Any]:
    """Return active habits and their daily progress."""
    habits = await list_habits(db, include_archived=False)
    return {
        "habits": [
            {
                "id": h.id,
                "name": h.name,
                "icon": h.icon,
                "unit": h.unit,
                "today_count": h.today_count,
                "target_per_day": h.target_per_day,
                "current_streak": h.current_streak,
                "longest_streak": h.longest_streak,
            }
            for h in habits
        ]
    }


async def execute_log_habit(
    db: aiosqlite.Connection,
    *,
    habit_name: str,
    count: int = 1,
    note: str = "",
) -> dict[str, Any]:
    """Fuzzy-match an active habit by name and record a check-in without creating duplicates."""
    query = habit_name.strip()
    habits = await list_habits(db, include_archived=False)
    if not habits:
        return {
            "status": "not_found",
            "message": "目前尚未建立任何追蹤習慣，請先至「習慣追蹤」頁面新增習慣。",
            "available_habits": [],
        }

    if not query:
        return {
            "status": "not_found",
            "message": "請提供要打卡的習慣名稱。",
            "available_habits": [h.name for h in habits],
        }

    q_lower = query.lower()
    matched = None

    # 1. Exact case-insensitive match
    for h in habits:
        if h.name.lower() == q_lower:
            matched = h
            break

    # 2. Substring match (query in habit.name or habit.name in query)
    if matched is None:
        for h in habits:
            h_lower = h.name.lower()
            if q_lower in h_lower or h_lower in q_lower:
                matched = h
                break

    if matched is None:
        available = [f"{h.icon} {h.name} ({h.unit})" for h in habits]
        return {
            "status": "not_found",
            "message": f"找不到名為「{query}」的習慣。請從既有習慣中選擇，不會自動建立重複習慣。",
            "available_habits": available,
        }

    safe_count = max(1, int(count))
    logged = await log_habit_checkin(
        db,
        matched.id,
        HabitLogCreate(count=safe_count, note=note.strip()),
    )
    if not logged:
        return {"error": f"Failed to log habit '{matched.name}'."}

    return {
        "status": "logged",
        "log": logged.model_dump(),
    }
