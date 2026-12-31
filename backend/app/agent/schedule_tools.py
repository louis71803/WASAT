"""Agent tools for full schedule/todo/reminder management (CRUD + Google Calendar/Tasks sync trigger)."""

from typing import Any

import aiosqlite

from app.scheduler.pomodoro import pomodoro_manager
from app.scheduler.schemas import ScheduleItemCreate, ScheduleItemUpdate
from app.scheduler.service import (
    create_schedule_item,
    delete_schedule_item,
    get_schedule_item,
    list_schedule_items,
    update_schedule_item,
)

LIST_SCHEDULES_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "list_schedules",
        "description": "List existing schedules, todos, or reminders with optional date range and status filters. 當使用者詢問今天或某天日曆／有什麼安排時，請將 kind 留空不要限制，以查出所有日曆與待辦。",
        "parameters": {
            "type": "object",
            "properties": {
                "start_date": {
                    "type": "string",
                    "description": "Optional start date filter (YYYY-MM-DD)",
                },
                "end_date": {
                    "type": "string",
                    "description": "Optional end date filter (YYYY-MM-DD)",
                },
                "kind": {
                    "type": "string",
                    "enum": ["schedule", "todo", "reminder"],
                    "description": "Filter by kind. 當使用者詢問今天或某天日曆／有什麼安排時，請將此留空不要限制。",
                },
                "include_completed": {
                    "type": "boolean",
                    "description": "Whether to include completed/done items (default false)",
                },
            },
        },
    },
}

CREATE_SCHEDULE_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "create_schedule",
        "description": (
            "Create a schedule event, todo item, or reminder (triggers Google Calendar or Tasks sync if enabled). "
            "記錄單純待辦或當日備忘（Google Task / todo）時 end_at 請留空；"
            "若使用者回報剛完成某活動（如閱讀、運動）想紀錄實際耗時於時間軸，可預設以回話當下時間作為 end_at"
            "（若剛結束番茄鐘可直接採用番茄鐘起訖時間），但應先簡短確認是剛剛完成還是稍早完成。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["schedule", "todo", "reminder"]},
                "title": {"type": "string"},
                "description": {"type": "string"},
                "category": {
                    "type": "string",
                    "description": "建議優先選用：學習與研究 / 工作與開發 / 社團與聚會 / 運動健身 / 留學與行政 / 生活與日常 / 休閒娛樂（未指定時將依標題自動推斷）",
                },
                "start_at": {"type": "string", "description": "ISO datetime YYYY-MM-DDTHH:MM:SS"},
                "end_at": {"type": "string", "description": "ISO datetime YYYY-MM-DDTHH:MM:SS (leave empty for pure todo/reminder)"},
                "remind_at": {"type": "string", "description": "ISO datetime YYYY-MM-DDTHH:MM:SS"},
            },
            "required": ["title"],
        },
    },
}

GET_POMODORO_STATUS_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "get_pomodoro_status",
        "description": "Query the real-time Pomodoro focus timer status (idle, running, paused, completed) and remaining seconds.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}

UPDATE_SCHEDULE_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "update_schedule",
        "description": "Update title, description, time range, remind time, or status of an existing schedule/todo/reminder item.",
        "parameters": {
            "type": "object",
            "properties": {
                "item_id": {"type": "integer", "description": "ID of the schedule item to update"},
                "title": {"type": "string", "description": "New title"},
                "description": {"type": "string", "description": "New description"},
                "start_at": {"type": "string", "description": "ISO datetime YYYY-MM-DDTHH:MM:SS"},
                "end_at": {"type": "string", "description": "ISO datetime YYYY-MM-DDTHH:MM:SS"},
                "remind_at": {"type": "string", "description": "ISO datetime YYYY-MM-DDTHH:MM:SS"},
                "status": {"type": "string", "enum": ["pending", "done", "cancelled"]},
            },
            "required": ["item_id"],
        },
    },
}

COMPLETE_SCHEDULE_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "complete_schedule",
        "description": "Mark a schedule or todo item as completed/done (or uncheck back to pending).",
        "parameters": {
            "type": "object",
            "properties": {
                "item_id": {"type": "integer", "description": "ID of the item"},
                "completed": {"type": "boolean", "description": "True to set done, False to set pending (default true)"},
            },
            "required": ["item_id"],
        },
    },
}

DELETE_SCHEDULE_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "delete_schedule",
        "description": "Delete a schedule or todo item (triggers Google deletion if synced).",
        "parameters": {
            "type": "object",
            "properties": {
                "item_id": {"type": "integer", "description": "ID of the item to delete"},
            },
            "required": ["item_id"],
        },
    },
}


async def execute_list_schedules(
    db: aiosqlite.Connection,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    kind: str | None = None,
    include_completed: bool = False,
) -> dict[str, Any]:
    """Query schedule items with optional start_date, end_date, kind, and status filters."""
    status_filter = None if include_completed else "pending"
    items = await list_schedule_items(
        db,
        kind=kind,
        status=status_filter,
        start_date=start_date,
        end_date=end_date,
        within_days=None if (start_date or end_date) else 30,
    )
    formatted = [
        {
            "id": i.id,
            "kind": i.kind,
            "title": i.title,
            "description": i.description,
            "category": i.category,
            "status": i.status,
            "start_at": i.start_at,
            "end_at": i.end_at,
            "remind_at": i.remind_at,
            "synced_providers": i.synced_providers,
        }
        for i in items
    ]
    return {"items": formatted, "count": len(formatted)}


async def execute_create_schedule(
    db: aiosqlite.Connection,
    *,
    kind: str = "schedule",
    title: str,
    description: str = "",
    category: str = "general",
    start_at: str | None = None,
    end_at: str | None = None,
    remind_at: str | None = None,
) -> dict[str, Any]:
    """Create a new schedule item."""
    item_req = ScheduleItemCreate(
        kind=kind,  # type: ignore[arg-type]
        title=title,
        description=description,
        category=category,
        start_at=start_at,
        end_at=end_at,
        remind_at=remind_at,
    )
    created = await create_schedule_item(db, item_req, emit_event=True)
    res = created.model_dump()
    res["status"] = "created"
    return res


async def execute_update_schedule(
    db: aiosqlite.Connection,
    *,
    item_id: int,
    title: str | None = None,
    description: str | None = None,
    start_at: str | None = None,
    end_at: str | None = None,
    remind_at: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    """Update existing schedule item with validation guard."""
    existing = await get_schedule_item(db, item_id)
    if not existing:
        return {
            "error": f"找不到 ID 為 {item_id} 的排程或任務項目，請先呼叫 list_schedules 核對正確 ID，切勿誤刪或誤改其他項目。"
        }

    patch = ScheduleItemUpdate(
        title=title,
        description=description,
        start_at=start_at,
        end_at=end_at,
        remind_at=remind_at,
        status=status,  # type: ignore[arg-type]
    )
    updated = await update_schedule_item(db, item_id, patch, emit_event=True)
    if not updated:
        return {"error": f"更新項目 #{item_id} 失敗。"}
    return {
        "status": "updated",
        "item": {
            "id": updated.id,
            "kind": updated.kind,
            "title": updated.title,
            "start_at": updated.start_at,
            "end_at": updated.end_at,
            "status": updated.status,
            "synced_providers": updated.synced_providers,
        },
    }


async def execute_complete_schedule(
    db: aiosqlite.Connection,
    *,
    item_id: int,
    completed: bool = True,
) -> dict[str, Any]:
    """Mark an item as done or pending."""
    target_status = "done" if completed else "pending"
    return await execute_update_schedule(db, item_id=item_id, status=target_status)


async def execute_delete_schedule(
    db: aiosqlite.Connection,
    *,
    item_id: int,
) -> dict[str, Any]:
    """Delete a schedule item by ID."""
    existing = await get_schedule_item(db, item_id)
    if not existing:
        return {
            "error": f"找不到 ID 為 {item_id} 的排程或任務項目，請先呼叫 list_schedules 核對正確 ID，切勿誤刪其他項目。"
        }

    ok = await delete_schedule_item(db, item_id, emit_event=True)
    if not ok:
        return {"error": f"刪除項目 #{item_id} 失敗。"}
    return {
        "status": "deleted",
        "deleted_item": {
            "id": existing.id,
            "kind": existing.kind,
            "title": existing.title,
        },
    }


def execute_get_pomodoro_status() -> dict[str, Any]:
    """Return real-time Pomodoro status calculated from UTC wall clock."""
    return pomodoro_manager.get_status().model_dump()


__all__ = [
    "COMPLETE_SCHEDULE_SCHEMA",
    "CREATE_SCHEDULE_SCHEMA",
    "DELETE_SCHEDULE_SCHEMA",
    "GET_POMODORO_STATUS_SCHEMA",
    "LIST_SCHEDULES_SCHEMA",
    "UPDATE_SCHEDULE_SCHEMA",
    "execute_complete_schedule",
    "execute_create_schedule",
    "execute_delete_schedule",
    "execute_get_pomodoro_status",
    "execute_list_schedules",
    "execute_update_schedule",
]
