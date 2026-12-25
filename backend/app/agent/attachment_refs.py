"""Shared assistant-to-user attachment reference queries (message_attachment_refs)."""

from __future__ import annotations

from typing import Any

import aiosqlite

from app.agent.attachment_governance import utc_now_str
from app.agent.schemas import AttachmentSummary

MAX_SHARED_ATTACHMENTS_PER_TURN = 4


def row_to_attachment_summary(row: aiosqlite.Row) -> AttachmentSummary:
    """Convert a message_attachments SQLite row into AttachmentSummary."""
    att_id = int(row["id"])
    return AttachmentSummary(
        id=att_id,
        conversation_id=row["conversation_id"],
        message_id=row["message_id"],
        filename=str(row["filename"]),
        mime_type=str(row["mime_type"]),
        kind=str(row["kind"]),
        file_category=str(row["file_category"] or "other"),
        file_size=int(row["file_size"] or 0),
        storage_path=str(row["storage_path"]),
        batch_group_id=row["batch_group_id"],
        chunk_index=row["chunk_index"],
        chunk_total=row["chunk_total"],
        page_range=row["page_range"],
        extracted_text=row["extracted_text"],
        is_pinned=bool(row["is_pinned"]),
        pin_reason=row["pin_reason"],
        expires_at=str(row["expires_at"]),
        file_deleted_at=row["file_deleted_at"],
        created_at=str(row["created_at"]),
        file_url=f"/api/v1/agent/attachments/{att_id}/file",
    )


async def get_attachments_by_message_ids(
    db: aiosqlite.Connection,
    message_ids: list[int],
) -> dict[int, list[AttachmentSummary]]:
    """Load both user-uploaded and assistant-shared attachments grouped by message_id."""
    unique_ids = list(dict.fromkeys(int(mid) for mid in message_ids))
    if not unique_ids:
        return {}
    ph = ", ".join("?" for _ in unique_ids)
    grouped: dict[int, list[AttachmentSummary]] = {}
    seen: dict[int, set[int]] = {}

    def _add(owner_mid: int, row: aiosqlite.Row) -> None:
        item = row_to_attachment_summary(row)
        bucket = seen.setdefault(owner_mid, set())
        if item.id not in bucket:
            bucket.add(item.id)
            grouped.setdefault(owner_mid, []).append(item)

    owned = await (
        await db.execute(
            f"SELECT * FROM message_attachments WHERE message_id IN ({ph}) ORDER BY id ASC",
            unique_ids,
        )
    ).fetchall()
    for r in owned:
        _add(int(r["message_id"]), r)

    shared = await (
        await db.execute(
            f"""
            SELECT r.message_id AS ref_message_id, ma.*
            FROM message_attachment_refs r
            JOIN message_attachments ma ON ma.id = r.attachment_id
            WHERE r.message_id IN ({ph})
            ORDER BY r.id ASC
            """,
            unique_ids,
        )
    ).fetchall()
    for r in shared:
        _add(int(r["ref_message_id"]), r)
    return grouped


async def attach_shared_refs_to_message(
    db: aiosqlite.Connection,
    message_id: int,
    attachment_ids: list[int],
) -> list[dict[str, Any]]:
    """Persist up to 4 deduplicated assistant-shared attachment refs and return summary dicts."""
    unique_ids = list(dict.fromkeys(int(aid) for aid in attachment_ids))[
        :MAX_SHARED_ATTACHMENTS_PER_TURN
    ]
    if not unique_ids:
        return []
    ph = ", ".join("?" for _ in unique_ids)
    rows = await (
        await db.execute(f"SELECT * FROM message_attachments WHERE id IN ({ph})", unique_ids)
    ).fetchall()
    by_id = {int(r["id"]): row_to_attachment_summary(r) for r in rows}
    ordered = [by_id[aid] for aid in unique_ids if aid in by_id]
    if not ordered:
        return []
    now_iso = utc_now_str()
    await db.executemany(
        """
        INSERT OR IGNORE INTO message_attachment_refs (message_id, attachment_id, created_at)
        VALUES (?, ?, ?)
        """,
        [(int(message_id), att.id, now_iso) for att in ordered],
    )
    await db.commit()
    return [att.model_dump() for att in ordered]
