"""FastAPI router for /api/v1/agent/attachments (upload, list, preview, patch, delete, cleanup)."""

from __future__ import annotations

from typing import Annotated

import aiosqlite
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse

from app.agent.attachments import (
    delete_attachment_by_id,
    get_attachment_by_id,
    list_attachments,
    purge_expired_attachments,
    resolve_attachment_disk_path,
    save_uploaded_attachment,
    update_attachment_metadata,
)
from app.agent.schemas import (
    AttachmentCleanupResponse,
    AttachmentPatchRequest,
    AttachmentSummary,
)
from app.core.database import get_db

router = APIRouter(prefix="/api/v1/agent/attachments", tags=["attachments"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.post("", response_model=AttachmentSummary, status_code=status.HTTP_201_CREATED)
async def upload_attachment_endpoint(
    db: DbConn,
    file: Annotated[UploadFile, File(...)],
    conversation_id: Annotated[int | None, Form()] = None,
    batch_group_id: Annotated[str | None, Form()] = None,
    chunk_index: Annotated[int | None, Form()] = None,
    chunk_total: Annotated[int | None, Form()] = None,
    page_range: Annotated[str | None, Form()] = None,
) -> AttachmentSummary:
    """Upload a single image or PDF (or batched PDF chunk) and persist processed file on disk."""
    raw_bytes = await file.read()
    try:
        return await save_uploaded_attachment(
            db,
            filename=file.filename or "upload",
            raw_bytes=raw_bytes,
            content_type=file.content_type,
            conversation_id=conversation_id,
            batch_group_id=(batch_group_id or "").strip() or None,
            chunk_index=chunk_index,
            chunk_total=chunk_total,
            page_range=(page_range or "").strip() or None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("", response_model=list[AttachmentSummary])
async def list_attachments_endpoint(
    db: DbConn,
    conversation_id: Annotated[int | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    pinned_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[AttachmentSummary]:
    """Query attachments filtered by conversation, category, or pinned status."""
    try:
        return await list_attachments(
            db,
            conversation_id=conversation_id,
            category=category,
            pinned_only=pinned_only,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{attachment_id}/file")
async def read_attachment_file_endpoint(attachment_id: int, db: DbConn) -> FileResponse:
    """Serve stored attachment file; return 410 Gone if the physical file was purged."""
    att = await get_attachment_by_id(db, attachment_id)
    if att is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    if att.file_deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Physical attachment file was purged after retention period; extracted text is preserved.",
        )
    try:
        disk_path = resolve_attachment_disk_path(att.storage_path)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if not disk_path.exists() or not disk_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Physical attachment file is no longer available on disk.",
        )
    return FileResponse(path=disk_path, media_type=att.mime_type, filename=att.filename)


@router.patch("/{attachment_id}", response_model=AttachmentSummary)
async def patch_attachment_endpoint(
    attachment_id: int,
    payload: AttachmentPatchRequest,
    db: DbConn,
) -> AttachmentSummary:
    """Update is_pinned, pin_reason, or file_category for an attachment."""
    try:
        updated = await update_attachment_metadata(
            db,
            attachment_id,
            is_pinned=payload.is_pinned,
            pin_reason=payload.pin_reason,
            file_category=payload.file_category,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    return updated


@router.delete("/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_attachment_endpoint(attachment_id: int, db: DbConn) -> None:
    """Manually delete an attachment row and its physical file."""
    deleted = await delete_attachment_by_id(db, attachment_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")


@router.post("/cleanup", response_model=AttachmentCleanupResponse)
async def trigger_attachment_cleanup_endpoint(db: DbConn) -> AttachmentCleanupResponse:
    """Manually trigger expiration cleanup for unpinned attachments older than retention window."""
    result = await purge_expired_attachments(db)
    return AttachmentCleanupResponse(**result)
