"""Attachment CRUD, upload validation, message binding, and metadata updates."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import aiosqlite

from app.agent.attachment_governance import (
    delete_attachment_by_id,
    delete_attachments_for_conversation,
    get_attachments_root,
    get_monthly_attachments_summary,
    is_auto_cleanup_enabled,
    purge_expired_attachments,
    register_attachment_cleanup_scheduler,
    resolve_attachment_disk_path,
    run_scheduled_attachment_cleanup,
    set_attachments_dir_override,
    utc_now_str,
)
from app.agent.attachment_media import (
    FILE_CATEGORIES,
    FILE_CATEGORY_SET,
    MAX_IMAGE_RAW_BYTES,
    MAX_PDF_RAW_BYTES,
    PdfExtractedPayload,
    detect_attachment_kind,
    encode_image_file_as_data_uri,
    extract_pdf_payload,
    guess_initial_category,
    process_image_bytes,
)
from app.agent.schemas import AttachmentSummary

MAX_STANDALONE_ATTACHMENTS = 4
MAX_BATCH_PDF_CHUNKS = 10
DEFAULT_RETENTION_DAYS = 30


def _row_to_summary(row: aiosqlite.Row) -> AttachmentSummary:
    att_id = int(row["id"])
    return AttachmentSummary(
        id=att_id, conversation_id=row["conversation_id"], message_id=row["message_id"],
        filename=str(row["filename"]), mime_type=str(row["mime_type"]), kind=str(row["kind"]),
        file_category=str(row["file_category"] or "other"), file_size=int(row["file_size"] or 0),
        storage_path=str(row["storage_path"]), batch_group_id=row["batch_group_id"],
        chunk_index=row["chunk_index"], chunk_total=row["chunk_total"], page_range=row["page_range"],
        extracted_text=row["extracted_text"], is_pinned=bool(row["is_pinned"]),
        pin_reason=row["pin_reason"], expires_at=str(row["expires_at"]),
        file_deleted_at=row["file_deleted_at"], created_at=str(row["created_at"]),
        file_url=f"/api/v1/agent/attachments/{att_id}/file",
    )


async def _get_retention_days(db: aiosqlite.Connection) -> int:
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'attachment_retention_days'")).fetchone()
    return max(1, int(str(row["value"]).strip())) if row and str(row["value"]).strip().isdigit() else DEFAULT_RETENTION_DAYS


def validate_turn_attachments(attachments: list[AttachmentSummary]) -> None:
    """Enforce max 4 standalone attachments, or max 10 chunks for a single batched PDF."""
    if not attachments:
        return
    group_ids = {a.batch_group_id for a in attachments if a.batch_group_id}
    if len(group_ids) == 1 and all(a.batch_group_id is not None and a.kind == "pdf" for a in attachments):
        if len(attachments) > MAX_BATCH_PDF_CHUNKS:
            raise ValueError(f"Batched PDF exceeds maximum of {MAX_BATCH_PDF_CHUNKS} chunks per turn.")
        return
    if len(attachments) > MAX_STANDALONE_ATTACHMENTS:
        raise ValueError(f"At most {MAX_STANDALONE_ATTACHMENTS} attachments are allowed per turn.")


async def validate_attachment_ids_for_turn(db: aiosqlite.Connection, attachment_ids: list[int]) -> list[AttachmentSummary]:
    """Load attachments by ID and validate existence & per-turn batch count limits."""
    unique_ids = list(dict.fromkeys(attachment_ids))
    if not unique_ids:
        return []
    ph = ", ".join("?" for _ in unique_ids)
    rows = await (await db.execute(f"SELECT * FROM message_attachments WHERE id IN ({ph})", unique_ids)).fetchall()
    by_id = {int(r["id"]): _row_to_summary(r) for r in rows}
    missing = [aid for aid in unique_ids if aid not in by_id]
    if missing:
        raise ValueError(f"Attachment IDs not found: {missing}")
    ordered = [by_id[aid] for aid in unique_ids]
    validate_turn_attachments(ordered)
    return ordered


async def save_uploaded_attachment(
    db: aiosqlite.Connection, *, filename: str, raw_bytes: bytes, content_type: str | None = None,
    conversation_id: int | None = None, batch_group_id: str | None = None, chunk_index: int | None = None,
    chunk_total: int | None = None, page_range: str | None = None, now_utc: datetime | None = None,
) -> AttachmentSummary:
    """Validate, process, write to disk under `data/attachments/YYYY-MM/`, and insert DB row."""
    clean_name = Path(filename or "upload").name.strip() or "upload"
    kind, mime = detect_attachment_kind(clean_name, content_type)
    if kind == "image":
        final_bytes, final_mime, ext = process_image_bytes(raw_bytes)
    else:
        if not raw_bytes:
            raise ValueError("Uploaded PDF is empty.")
        if len(raw_bytes) > MAX_PDF_RAW_BYTES:
            raise ValueError("PDF exceeds the 15 MB upload limit.")
        final_bytes, final_mime, ext = raw_bytes, mime, ".pdf"

    now_dt = (now_utc or datetime.now(UTC)).astimezone(UTC)
    storage_rel_posix = f"attachments/{now_dt.strftime('%Y-%m')}/{uuid.uuid4().hex}{ext}"
    disk_path = resolve_attachment_disk_path(storage_rel_posix)
    disk_path.parent.mkdir(parents=True, exist_ok=True)
    disk_path.write_bytes(final_bytes)

    retention_days = await _get_retention_days(db)
    created_iso = utc_now_str(now_dt)
    expires_iso = utc_now_str(now_dt + timedelta(days=retention_days))
    category = guess_initial_category(kind, clean_name)

    cur = await db.execute(
        """
        INSERT INTO message_attachments (
            conversation_id, message_id, filename, mime_type, kind, file_category,
            file_size, storage_path, batch_group_id, chunk_index, chunk_total, page_range,
            extracted_text, is_pinned, pin_reason, expires_at, file_deleted_at, created_at
        ) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 0, NULL, ?, NULL, ?)
        """,
        (
            conversation_id, clean_name, final_mime, kind, category, len(final_bytes),
            storage_rel_posix, batch_group_id, chunk_index, chunk_total, page_range, expires_iso, created_iso,
        ),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM message_attachments WHERE id = ?", (cur.lastrowid,))).fetchone()
    assert row is not None
    return _row_to_summary(row)


async def get_attachment_by_id(db: aiosqlite.Connection, attachment_id: int) -> AttachmentSummary | None:
    """Fetch a single attachment by primary key."""
    row = await (await db.execute("SELECT * FROM message_attachments WHERE id = ?", (attachment_id,))).fetchone()
    return _row_to_summary(row) if row else None


async def list_attachments(
    db: aiosqlite.Connection, *, conversation_id: int | None = None, category: str | None = None,
    pinned_only: bool = False, bound_only: bool = False, limit: int = 30,
) -> list[AttachmentSummary]:
    """Query stored attachments filtered by conversation, category, pinned, or bound status."""
    clauses: list[str] = []
    params: list[Any] = []
    if conversation_id is not None:
        clauses.append("conversation_id = ?")
        params.append(conversation_id)
    if category:
        if category not in FILE_CATEGORY_SET:
            raise ValueError(f"Invalid file_category: {category}")
        clauses.append("file_category = ?")
        params.append(category)
    if pinned_only:
        clauses.append("is_pinned = 1")
    if bound_only:
        clauses.append("message_id IS NOT NULL")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(max(1, min(limit, 100)))
    rows = await (await db.execute(f"SELECT * FROM message_attachments {where} ORDER BY id DESC LIMIT ?", params)).fetchall()
    return [_row_to_summary(r) for r in rows]


async def get_attachments_for_conversation(db: aiosqlite.Connection, conversation_id: int) -> dict[int, list[AttachmentSummary]]:
    """Return attachments grouped by message_id for a conversation thread."""
    rows = await (await db.execute(
        "SELECT * FROM message_attachments WHERE conversation_id = ? AND message_id IS NOT NULL ORDER BY id ASC",
        (conversation_id,),
    )).fetchall()
    grouped: dict[int, list[AttachmentSummary]] = {}
    for r in rows:
        item = _row_to_summary(r)
        if item.message_id is not None:
            grouped.setdefault(item.message_id, []).append(item)
    return grouped


async def bind_attachments_to_message(
    db: aiosqlite.Connection, attachment_ids: list[int], conversation_id: int, message_id: int,
) -> list[AttachmentSummary]:
    """Verify attachment existence & batch limits, then bind to conversation_id and message_id."""
    ordered = await validate_attachment_ids_for_turn(db, attachment_ids)
    if not ordered:
        return []
    unique_ids = [a.id for a in ordered]
    ph = ", ".join("?" for _ in unique_ids)
    await db.execute(
        f"UPDATE message_attachments SET conversation_id = ?, message_id = ? WHERE id IN ({ph})",
        [conversation_id, message_id, *unique_ids],
    )
    await db.commit()
    rows = await (await db.execute(f"SELECT * FROM message_attachments WHERE id IN ({ph}) ORDER BY id ASC", unique_ids)).fetchall()
    return [_row_to_summary(r) for r in rows]


async def update_attachment_extraction(
    db: aiosqlite.Connection, attachment_id: int, *, extracted_text: str | None = None, file_category: str | None = None,
) -> None:
    """Persist Vision/PDF extracted text and optional normalized file_category."""
    updates: list[str] = []
    params: list[Any] = []
    if extracted_text is not None:
        updates.append("extracted_text = ?")
        params.append(extracted_text)
    if file_category is not None and file_category in FILE_CATEGORY_SET:
        updates.append("file_category = ?")
        params.append(file_category)
    if updates:
        await db.execute(f"UPDATE message_attachments SET {', '.join(updates)} WHERE id = ?", [*params, attachment_id])
        await db.commit()


async def update_attachment_metadata(
    db: aiosqlite.Connection, attachment_id: int, *, is_pinned: bool | None = None,
    pin_reason: str | None = None, file_category: str | None = None,
) -> AttachmentSummary | None:
    """Update pin status, pin reason, or validated file_category."""
    if not await get_attachment_by_id(db, attachment_id):
        return None
    updates: list[str] = []
    params: list[Any] = []
    if is_pinned is not None:
        updates.append("is_pinned = ?")
        params.append(1 if is_pinned else 0)
    if pin_reason is not None:
        updates.append("pin_reason = ?")
        params.append(pin_reason.strip() or None)
    if file_category is not None:
        if file_category not in FILE_CATEGORY_SET:
            raise ValueError(f"Invalid file_category '{file_category}'. Allowed: {', '.join(FILE_CATEGORIES)}")
        updates.append("file_category = ?")
        params.append(file_category)
    if updates:
        await db.execute(f"UPDATE message_attachments SET {', '.join(updates)} WHERE id = ?", [*params, attachment_id])
        await db.commit()
    return await get_attachment_by_id(db, attachment_id)


__all__ = [
    "FILE_CATEGORIES", "FILE_CATEGORY_SET", "MAX_BATCH_PDF_CHUNKS", "MAX_IMAGE_RAW_BYTES",
    "MAX_PDF_RAW_BYTES", "MAX_STANDALONE_ATTACHMENTS", "PdfExtractedPayload",
    "bind_attachments_to_message", "delete_attachment_by_id", "delete_attachments_for_conversation",
    "detect_attachment_kind", "encode_image_file_as_data_uri", "extract_pdf_payload",
    "get_attachment_by_id", "get_attachments_for_conversation", "get_attachments_root",
    "get_monthly_attachments_summary", "is_auto_cleanup_enabled", "list_attachments",
    "process_image_bytes", "purge_expired_attachments", "register_attachment_cleanup_scheduler",
    "resolve_attachment_disk_path", "run_scheduled_attachment_cleanup", "save_uploaded_attachment",
    "set_attachments_dir_override", "update_attachment_extraction", "update_attachment_metadata",
    "validate_attachment_ids_for_turn", "validate_turn_attachments",
]
