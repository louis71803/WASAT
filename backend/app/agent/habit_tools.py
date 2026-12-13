"""Agent habit tracking tools (create_habit, list_habits, and log_habit with fuzzy matching)."""

from typing import Any

import aiosqlite

from app.habits.schemas import HabitCreate, HabitLogCreate
from app.habits.service import create_habit, list_habits, log_habit_checkin

CREATE_HABIT_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "create_habit",
        "description": "Create a new daily or weekly tracked habit with an optional target end date (e.g. for reading challenges or temporary goals).",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Habit name (e.g. '每日閱讀《說理》50頁', '運動重訓', '早起一杯溫水')",
                },
                "target_per_day": {
                    "type": "integer",
                    "description": "Target count or units per day (default 1, >= 1)",
                },
                "frequency_type": {
                    "type": "string",
                    "enum": ["daily", "weekly"],
                    "description": "Habit frequency type: 'daily' or 'weekly' (default 'daily')",
                },
                "target_per_week": {
                    "type": "integer",
                    "description": "Target active days per week for weekly habits (1-7, e.g. 4 for 4 days/week)",
                },
                "unit": {
                    "type": "string",
                    "description": "Measurement unit (default '次', e.g. '頁', '分鐘', '杯', '公里')",
                },
                "icon": {
                    "type": "string",
                    "description": "Single emoji icon representing the habit (default '✨')",
                },
                "color": {
                    "type": "string",
                    "description": "6-digit hex color code for heatmaps (default '#22C55E')",
                },
                "end_date": {
                    "type": "string",
                    "description": "Optional target completion date formatted as YYYY-MM-DD. Leave empty or null for ongoing permanent habits.",
                },
            },
            "required": ["name"],
        },
    },
}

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
) -> dict[str, Any]:
    """Create a new habit or return friendly conflict message if already exists."""
    clean_name = name.strip()
    if not clean_name:
        return {"status": "error", "message": "習慣名稱不可為空。"}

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
            ),
        )
        msg_target = (
            f"每週目標 {habit.target_per_week or 1} 天"
            if habit.frequency_type == "weekly"
            else f"每日目標 {habit.target_per_day} {habit.unit}"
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
    """Return active habits and their daily / weekly progress."""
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
