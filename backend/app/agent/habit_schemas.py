"""JSON Schemas for Agent habit tracking and journal history tools."""

from typing import Any

CREATE_HABIT_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "create_habit",
        "description": "Create a new daily, weekly, or finite-target tracked habit (e.g. reading a 320-page book or weekly workout).",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Habit name (e.g. '每日閱讀《說理》', '運動重訓')"},
                "target_per_day": {"type": "integer", "description": "Target count or units per day (default 1, >= 1)"},
                "frequency_type": {"type": "string", "enum": ["daily", "weekly"]},
                "target_per_week": {"type": "integer", "description": "Target active days per week (1-7)"},
                "unit": {"type": "string", "description": "Measurement unit (default '次', e.g. '頁', '分鐘', '公里')"},
                "icon": {"type": "string", "description": "Single emoji icon (default '✨')"},
                "color": {"type": "string", "description": "6-digit hex color code (default '#22C55E')"},
                "end_date": {"type": "string", "description": "Optional target end date YYYY-MM-DD"},
                "log_schema_hint": {"type": "string", "enum": ["general", "reading", "workout", "study", "custom"]},
                "total_target": {"type": "number", "description": "Optional finite total goal (e.g. 320 pages for a book)"},
                "initial_progress": {"type": "number", "description": "Optional starting progress already completed before creating"},
            },
            "required": ["name"],
        },
    },
}

LIST_HABITS_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "list_habits",
        "description": "List the user's active tracked habits along with today's progress, finite-target pace, and current streak.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}

LOG_HABIT_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "log_habit",
        "description": (
            "Log a habit check-in and optional reading/workout/study note into habit_entries (1:1 synced with habit_logs). "
            "Use amount for delta completed this session OR progress_to when the user reports an absolute milestone "
            "(e.g. '讀到第 142 頁' -> progress_to=142; Python computes the delta deterministically)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "habit_name": {"type": "string", "description": "Name or keyword of the tracked habit"},
                "count": {"type": "integer", "description": "Legacy integer count completed (default 1)"},
                "amount": {"type": "number", "description": "Numeric delta completed this session (supports decimals e.g. 2.5 km or 25 pages)"},
                "progress_to": {"type": "number", "description": "Absolute cumulative progress reached (e.g. page 142); mutually exclusive with amount"},
                "note": {"type": "string", "description": "Optional short note (alias for summary)"},
                "summary": {"type": "string", "description": "Concise 1-line title/takeaway of this session (<= 200 chars)"},
                "content_md": {"type": "string", "description": "Full free-form reading reflection, study note, or workout log in Markdown"},
                "metrics": {"type": "object", "description": "Optional numeric/structured metrics (e.g. {'weight_kg': 80, 'sets': 5, 'reps': 5, 'chapter': 'Ch.4'})"},
                "tags": {"type": "array", "items": {"type": "string"}, "description": "Optional concise tags"},
            },
            "required": ["habit_name"],
        },
    },
}

GET_HABIT_HISTORY_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "get_habit_history",
        "description": (
            "Read recent habit_entries notes, reflections, metrics, and cumulative progress for a habit "
            "(e.g. answering '昨天《說理》讀到哪？學了什麼？' or '上個月深蹲最重推多少？')."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "habit_name": {"type": "string", "description": "Habit name or keyword (matches active and archived habits)"},
                "days": {"type": "integer", "description": "Trailing days window (default 14, max 3650)"},
                "keyword": {"type": "string", "description": "Optional keyword filter across summary, content_md, and tags"},
                "limit": {"type": "integer", "description": "Max entries to return (default 10, max 30)"},
            },
            "required": ["habit_name"],
        },
    },
}

__all__ = [
    "CREATE_HABIT_SCHEMA",
    "GET_HABIT_HISTORY_SCHEMA",
    "LIST_HABITS_SCHEMA",
    "LOG_HABIT_SCHEMA",
]
