"""Agent tools for pinning, categorizing, and listing stored attachments."""

from __future__ import annotations

from typing import Any

import aiosqlite

from app.agent.attachments import (
    FILE_CATEGORIES,
    get_attachment_by_id,
    list_attachments,
    resolve_attachment_disk_path,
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

SEND_ATTACHMENT_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "send_attachment",
        "description": (
            "當使用者要求查看、調出、寄出或傳送先前上傳過的圖片、收據、發票、海報或 PDF 檔案時，"
            "請先從歷史紀錄或呼叫 list_attachments 取得 attachment_id，"
            "並呼叫本工具實際把檔案發送給使用者顯示，不要只用文字報編號。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "attachment_id": {
                    "type": "integer",
                    "description": "欲發送給使用者的附件 ID（必填）。",
                },
                "caption": {
                    "type": "string",
                    "description": "選填的簡短檔案說明。",
                },
            },
            "required": ["attachment_id"],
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


async def execute_send_attachment(
    db: aiosqlite.Connection,
    args: dict[str, Any],
) -> dict[str, Any]:
    """Validate and queue a stored attachment to be sent back to the user in the assistant reply."""
    raw_id = args.get("attachment_id")
    if raw_id is None:
        return {"ok": False, "reason": "missing_attachment_id", "message": "請提供有效的 attachment_id。"}
    try:
        att_id = int(raw_id)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "invalid_attachment_id", "message": "attachment_id 格式不正確。"}

    att = await get_attachment_by_id(db, att_id)
    if att is None:
        return {"ok": False, "reason": "not_found", "message": f"找不到編號 #{att_id} 的附件紀錄。"}

    disk_exists = False
    if att.file_deleted_at is None and att.storage_path:
        try:
            disk_path = resolve_attachment_disk_path(att.storage_path)
            disk_exists = disk_path.exists() and disk_path.is_file()
        except ValueError:
            disk_exists = False

    if att.file_deleted_at is not None or not disk_exists:
        return {
            "ok": False,
            "reason": "original_file_purged",
            "message": "該附件原檔已滿 30 天自動清理，僅保留文字摘錄，無法發送原圖。",
            "extracted_text": att.extracted_text or "",
        }

    caption = str(args.get("caption") or "").strip()
    result: dict[str, Any] = {
        "ok": True,
        "shared_attachment_id": att.id,
        "filename": att.filename,
        "kind": att.kind,
        "file_category": att.file_category,
        "message": "已將檔案附於本輪回覆中發送給使用者。",
    }
    if caption:
        result["caption"] = caption
    return result
