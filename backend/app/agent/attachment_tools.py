"""Agent tools for pinning, categorizing, and listing stored attachments."""

from __future__ import annotations

from typing import Any

import aiosqlite

from app.agent.attachments import (
    FILE_CATEGORIES,
    get_attachment_by_id,
    list_attachments,
    update_attachment_metadata,
)

PIN_ATTACHMENT_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "pin_attachment",
        "description": (
            "Pin or unpin an uploaded image/PDF attachment so it is protected from 30-day auto-deletion, "
            "and optionally update its file_category or pin_reason. "
            "When the user says '這份合約很重要不能刪' or '把剛剛那張算發票類', call this tool."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "attachment_id": {
                    "type": "integer",
                    "description": "Exact attachment ID if known (from attachment context or list_attachments).",
                },
                "filename_keyword": {
                    "type": "string",
                    "description": "Optional filename or extracted-text keyword to locate the target attachment.",
                },
                "pinned": {
                    "type": "boolean",
                    "description": "True to pin and protect from auto-cleanup (default True); False to unpin.",
                },
                "reason": {
                    "type": "string",
                    "description": "Short reason why this attachment is important (e.g. '租屋合約').",
                },
                "file_category": {
                    "type": "string",
                    "enum": list(FILE_CATEGORIES),
                    "description": "Optional standardized category override.",
                },
            },
        },
    },
}

LIST_ATTACHMENTS_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "list_attachments",
        "description": "List stored image/PDF attachments filtered by category or pinned status.",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": list(FILE_CATEGORIES),
                    "description": "Optional category filter.",
                },
                "pinned_only": {
                    "type": "boolean",
                    "description": "When true, return only pinned attachments.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Max items to return (default 10, max 30).",
                },
            },
        },
    },
}


async def _find_target_attachment_id(
    db: aiosqlite.Connection,
    *,
    conversation_id: int | None,
    attachment_id: int | None,
    filename_keyword: str | None,
) -> int | None:
    if attachment_id is not None:
        found = await get_attachment_by_id(db, attachment_id)
        return found.id if found else None

    kw = (filename_keyword or "").strip()
    if kw:
        like_pat = f"%{kw}%"
        if conversation_id is not None:
            row = await (
                await db.execute(
                    """
                    SELECT id FROM message_attachments
                    WHERE conversation_id = ? AND (filename LIKE ? OR COALESCE(extracted_text, '') LIKE ?)
                    ORDER BY id DESC LIMIT 1
                    """,
                    (conversation_id, like_pat, like_pat),
                )
            ).fetchone()
            if row:
                return int(row["id"])
        row = await (
            await db.execute(
                """
                SELECT id FROM message_attachments
                WHERE filename LIKE ? OR COALESCE(extracted_text, '') LIKE ?
                ORDER BY id DESC LIMIT 1
                """,
                (like_pat, like_pat),
            )
        ).fetchone()
        if row:
            return int(row["id"])

    if conversation_id is not None:
        row = await (
            await db.execute(
                "SELECT id FROM message_attachments WHERE conversation_id = ? ORDER BY id DESC LIMIT 1",
                (conversation_id,),
            )
        ).fetchone()
        if row:
            return int(row["id"])

    row = await (await db.execute("SELECT id FROM message_attachments ORDER BY id DESC LIMIT 1")).fetchone()
    return int(row["id"]) if row else None


async def execute_pin_attachment(
    db: aiosqlite.Connection,
    *,
    conversation_id: int | None = None,
    attachment_id: int | None = None,
    filename_keyword: str | None = None,
    pinned: bool = True,
    reason: str | None = None,
    file_category: str | None = None,
) -> dict[str, Any]:
    """Pin/unpin or re-categorize a target attachment."""
    target_id = await _find_target_attachment_id(
        db,
        conversation_id=conversation_id,
        attachment_id=attachment_id,
        filename_keyword=filename_keyword,
    )
    if target_id is None:
        return {"ok": False, "error": "找不到符合條件的附件紀錄。"}

    updated = await update_attachment_metadata(
        db,
        target_id,
        is_pinned=pinned,
        pin_reason=reason,
        file_category=file_category,
    )
    if updated is None:
        return {"ok": False, "error": f"Attachment #{target_id} not found."}

    return {
        "ok": True,
        "id": updated.id,
        "filename": updated.filename,
        "file_category": updated.file_category,
        "is_pinned": updated.is_pinned,
        "pin_reason": updated.pin_reason,
        "file_deleted": updated.file_deleted_at is not None,
    }


async def execute_list_attachments(
    db: aiosqlite.Connection,
    *,
    category: str | None = None,
    pinned_only: bool = False,
    limit: int = 10,
) -> dict[str, Any]:
    """Return compact attachment list with 80-char extracted preview for Agent inspection."""
    items = await list_attachments(
        db,
        category=category,
        pinned_only=pinned_only,
        bound_only=True,
        limit=max(1, min(limit, 30)),
    )
    return {
        "count": len(items),
        "attachments": [
            {
                "id": it.id,
                "filename": it.filename,
                "kind": it.kind,
                "file_category": it.file_category,
                "created_at": it.created_at,
                "is_pinned": it.is_pinned,
                "pin_reason": it.pin_reason,
                "file_deleted": it.file_deleted_at is not None,
                "extracted_preview": (it.extracted_text or "")[:80],
            }
            for it in items
        ],
    }
