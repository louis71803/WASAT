"""Tool definitions, 11-domain registry, and reverse lookup map for the W.A.S.A.T. Agent."""

from typing import Any

from app.agent.attachment_tools import (
    LIST_ATTACHMENTS_SCHEMA,
    PIN_ATTACHMENT_SCHEMA,
    SEND_ATTACHMENT_SCHEMA,
)
from app.agent.diary_tools import (
    SEARCH_DIARY_SCHEMA,
    WRITE_DIARY_SCHEMA,
)
from app.agent.finance_schemas import FINANCE_TOOLS_SCHEMAS
from app.agent.forget_tools import (
    EXECUTE_FORGET_PLAN_SCHEMA,
    PLAN_FORGET_MEMORY_SCHEMA,
)
from app.agent.goal_schemas import GOAL_TOOLS_SCHEMAS
from app.agent.habit_tools import (
    CREATE_HABIT_SCHEMA,
    GET_HABIT_HISTORY_SCHEMA,
    LIST_HABITS_SCHEMA,
    LOG_HABIT_SCHEMA,
)
from app.agent.notification_tools import ACKNOWLEDGE_NOTIFICATION_SCHEMA
from app.agent.profile_tools import (
    DELETE_USER_PREFERENCE_SCHEMA,
    SAVE_USER_PREFERENCE_SCHEMA,
)
from app.agent.schedule_tools import (
    COMPLETE_SCHEDULE_SCHEMA,
    CREATE_SCHEDULE_SCHEMA,
    DELETE_SCHEDULE_SCHEMA,
    GET_POMODORO_STATUS_SCHEMA,
    LIST_SCHEDULES_SCHEMA,
    UPDATE_SCHEDULE_SCHEMA,
)
from app.agent.sticker_hook import SEND_STICKER_SCHEMA
from app.agent.web_tools import READ_WEBPAGE_SCHEMA, WEB_SEARCH_SCHEMA

START_POMODORO_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "start_pomodoro",
        "description": "Start a Pomodoro focus timer session.",
        "parameters": {
            "type": "object",
            "properties": {
                "task_title": {"type": "string"},
                "duration_sec": {"type": "integer", "description": "Seconds (default 1500)"},
            },
            "required": ["task_title"],
        },
    },
}

SEARCH_MEMORY_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "search_memory",
        "description": "Search past conversations for keywords or facts.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
}

TOOLS_BY_DOMAIN: dict[str, list[dict[str, Any]]] = {
    "finance": list(FINANCE_TOOLS_SCHEMAS),
    "schedule": [
        CREATE_SCHEDULE_SCHEMA,
        LIST_SCHEDULES_SCHEMA,
        UPDATE_SCHEDULE_SCHEMA,
        COMPLETE_SCHEDULE_SCHEMA,
        DELETE_SCHEDULE_SCHEMA,
        START_POMODORO_SCHEMA,
        GET_POMODORO_STATUS_SCHEMA,
    ],
    "habit": [
        CREATE_HABIT_SCHEMA,
        LIST_HABITS_SCHEMA,
        LOG_HABIT_SCHEMA,
        GET_HABIT_HISTORY_SCHEMA,
    ],
    "attachment": [
        PIN_ATTACHMENT_SCHEMA,
        LIST_ATTACHMENTS_SCHEMA,
        SEND_ATTACHMENT_SCHEMA,
        SEND_STICKER_SCHEMA,
    ],
    "forget": [
        PLAN_FORGET_MEMORY_SCHEMA,
        EXECUTE_FORGET_PLAN_SCHEMA,
    ],
    "diary": [
        WRITE_DIARY_SCHEMA,
        SEARCH_DIARY_SCHEMA,
    ],
    "profile": [
        SAVE_USER_PREFERENCE_SCHEMA,
        DELETE_USER_PREFERENCE_SCHEMA,
    ],
    "notification": [
        ACKNOWLEDGE_NOTIFICATION_SCHEMA,
    ],
    "memory_search": [
        SEARCH_MEMORY_SCHEMA,
    ],
    "web_search": [
        WEB_SEARCH_SCHEMA,
        READ_WEBPAGE_SCHEMA,
    ],
    "goal": list(GOAL_TOOLS_SCHEMAS),
}

TOOL_NAME_TO_DOMAIN: dict[str, str] = {
    str(schema["function"]["name"]): domain
    for domain, schemas in TOOLS_BY_DOMAIN.items()
    for schema in schemas
}

# Full 28-tool schema list preserved for backward compatibility
AGENT_TOOLS_SCHEMA: list[dict[str, Any]] = [
    *FINANCE_TOOLS_SCHEMAS,
    CREATE_SCHEDULE_SCHEMA,
    LIST_SCHEDULES_SCHEMA,
    UPDATE_SCHEDULE_SCHEMA,
    COMPLETE_SCHEDULE_SCHEMA,
    DELETE_SCHEDULE_SCHEMA,
    START_POMODORO_SCHEMA,
    SEARCH_MEMORY_SCHEMA,
    GET_POMODORO_STATUS_SCHEMA,
    SAVE_USER_PREFERENCE_SCHEMA,
    DELETE_USER_PREFERENCE_SCHEMA,
    CREATE_HABIT_SCHEMA,
    LIST_HABITS_SCHEMA,
    LOG_HABIT_SCHEMA,
    GET_HABIT_HISTORY_SCHEMA,
    WRITE_DIARY_SCHEMA,
    SEARCH_DIARY_SCHEMA,
    ACKNOWLEDGE_NOTIFICATION_SCHEMA,
    PLAN_FORGET_MEMORY_SCHEMA,
    EXECUTE_FORGET_PLAN_SCHEMA,
    PIN_ATTACHMENT_SCHEMA,
    LIST_ATTACHMENTS_SCHEMA,
    SEND_ATTACHMENT_SCHEMA,
    SEND_STICKER_SCHEMA,
    *GOAL_TOOLS_SCHEMAS,
]

__all__ = [
    "AGENT_TOOLS_SCHEMA",
    "SAVE_USER_PREFERENCE_SCHEMA",
    "SEARCH_MEMORY_SCHEMA",
    "START_POMODORO_SCHEMA",
    "TOOLS_BY_DOMAIN",
    "TOOL_NAME_TO_DOMAIN",
]
