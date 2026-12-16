"""Agent tool for acknowledging pending notifications naturally from chat."""

from typing import Any, Literal

import aiosqlite

from app.notifications.service import acknowledge_matching_notification

ACKNOWLEDGE_NOTIFICATION_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "acknowledge_notification",
        "description": (
            "Mark a recent pending notification/reminder as 'done' (user completed it, e.g., drank water or stretched) "
            "or 'dismissed' (user skipped/ignored it) when mentioned naturally in chat."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["done", "dismissed"],
                    "description": "Use 'done' when the user completed the reminded action, or 'dismissed' if skipped.",
                },
                "notification_id": {
                    "type": "integer",
                    "description": "Exact pending notification ID if known from the Pending Notifications context.",
                },
                "keyword": {
                    "type": "string",
                    "description": "Short keyword describing the reminder (e.g. '喝水', '伸展', '記帳') if ID is not provided.",
                },
            },
            "required": ["status"],
        },
    },
}


async def execute_acknowledge_notification(
    db: aiosqlite.Connection,
    *,
    status: str = "done",
    notification_id: int | None = None,
    keyword: str | None = None,
    channel: str = "discord",
) -> dict[str, Any]:
    """Acknowledge a matching pending notification and return structured tool result."""
    clean_status: Literal["done", "dismissed"] = "dismissed" if status == "dismissed" else "done"
    ack_channel = channel if channel in ("web", "discord", "cubic") else "web"
    acked = await acknowledge_matching_notification(
        db,
        keyword=keyword,
        notification_id=notification_id,
        status=clean_status,
        channel=ack_channel,
    )
    if acked is None:
        return {
            "status": "not_found",
            "message": "No matching pending notification found within the last 6 hours.",
        }
    return {
        "status": "acknowledged",
        "notification": acked.model_dump(),
    }
