"""Tool definitions and schemas for the W.A.S.A.T. Agent."""

from typing import Any

from app.agent.attachment_tools import (
    LIST_ATTACHMENTS_SCHEMA,
    PIN_ATTACHMENT_SCHEMA,
)
from app.agent.diary_tools import (
    SEARCH_DIARY_SCHEMA,
    WRITE_DIARY_SCHEMA,
)
from app.agent.forget_tools import (
    EXECUTE_FORGET_PLAN_SCHEMA,
    PLAN_FORGET_MEMORY_SCHEMA,
)
from app.agent.habit_tools import (
    CREATE_HABIT_SCHEMA,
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

AGENT_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_finance_options",
            "description": "Get active Firefly III asset accounts (with currencies), enabled currencies, and categories.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_transaction",
            "description": "Step 1 of HITL: create a pending transaction draft for confirmation. Never write directly. Call once per expense item if the user logs multiple items.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Expense description"},
                    "amount": {"type": "number", "description": "Transaction amount"},
                    "currency": {
                        "type": "string",
                        "description": "Optional ISO code (e.g. TWD, EUR, USD). Leave empty (\"\") when the user did not specify a currency so the system automatically inherits the source asset account's currency.",
                    },
                    "category": {"type": "string", "description": "Category name"},
                    "source_name": {"type": "string", "description": "Source asset account name"},
                    "destination_name": {"type": "string", "description": "Destination account"},
                    "tx_type": {"type": "string", "enum": ["withdrawal", "deposit", "transfer"]},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional tag names from available tags list",
                    },
                    "date": {"type": "string", "description": "YYYY-MM-DD"},
                },
                "required": ["title", "amount"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "confirm_transaction",
            "description": "Step 2 of HITL: confirm a pending transaction draft and commit to Firefly III.",
            "parameters": {
                "type": "object",
                "properties": {
                    "draft_id": {"type": "integer", "description": "ID of the draft"},
                    "title": {"type": "string"},
                    "amount": {"type": "number"},
                    "currency": {"type": "string"},
                    "source_name": {"type": "string"},
                    "destination_name": {"type": "string"},
                    "category": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "date": {"type": "string"},
                },
                "required": ["draft_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_transaction_draft",
            "description": "Cancel a pending transaction draft.",
            "parameters": {
                "type": "object",
                "properties": {"draft_id": {"type": "integer"}},
                "required": ["draft_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_finance",
            "description": "Query spending summary and top categories for a single currency.",
            "parameters": {
                "type": "object",
                "properties": {
                    "range": {"type": "string", "enum": ["today", "month"]},
                    "currency": {"type": "string", "description": "Currency code like TWD, EUR"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_recent_transactions",
            "description": "List recently recorded Firefly III transactions (with tx_id, date, title, amount, currency, source_name, category, tags). Call this first to find the exact tx_id when the user wants to inspect or edit a previously recorded transaction.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of recent transactions to fetch (1-50, default 10)",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_transaction",
            "description": "Directly update an already recorded Firefly III transaction by tx_id (e.g., add/change tags like ['Needs'], update category, title, amount, accounts, date, or notes). Unspecified fields are preserved intact.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tx_id": {"type": "string", "description": "Firefly III transaction ID from list_recent_transactions"},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Complete replacement tag list for the transaction, e.g. ['Needs']",
                    },
                    "category": {"type": "string", "description": "Updated category name"},
                    "title": {"type": "string", "description": "Updated transaction description/title"},
                    "amount": {"type": "number", "description": "Updated positive amount"},
                    "source_name": {"type": "string", "description": "Updated source account name"},
                    "destination_name": {"type": "string", "description": "Updated destination account name"},
                    "tx_date": {"type": "string", "description": "Updated date YYYY-MM-DD"},
                    "notes": {"type": "string", "description": "Updated transaction notes"},
                },
                "required": ["tx_id"],
            },
        },
    },
    CREATE_SCHEDULE_SCHEMA,
    LIST_SCHEDULES_SCHEMA,
    UPDATE_SCHEDULE_SCHEMA,
    COMPLETE_SCHEDULE_SCHEMA,
    DELETE_SCHEDULE_SCHEMA,
    {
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
    },
    {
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
    },
    GET_POMODORO_STATUS_SCHEMA,
    SAVE_USER_PREFERENCE_SCHEMA,
    DELETE_USER_PREFERENCE_SCHEMA,
    CREATE_HABIT_SCHEMA,
    LIST_HABITS_SCHEMA,
    LOG_HABIT_SCHEMA,
    WRITE_DIARY_SCHEMA,
    SEARCH_DIARY_SCHEMA,
    ACKNOWLEDGE_NOTIFICATION_SCHEMA,
    PLAN_FORGET_MEMORY_SCHEMA,
    EXECUTE_FORGET_PLAN_SCHEMA,
    PIN_ATTACHMENT_SCHEMA,
    LIST_ATTACHMENTS_SCHEMA,
]
