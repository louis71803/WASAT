"""FastAPI routes for hot backup export, local snapshots, and safe restore."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.backup.restore import (
    MAX_RESTORE_UPLOAD_BYTES,
    restore_backup_archive,
    restore_from_local_snapshot,
)
from app.backup.schemas import (
    BackupExportRequest,
    BackupStatusResponse,
    RestoreResponse,
    SnapshotInfo,
)
from app.backup.service import (
    DEFAULT_RETENTION_COUNT,
    build_backup_zip_file,
    cleanup_temp_backup_zip,
    get_backup_status,
    run_daily_auto_snapshot,
)

router = APIRouter(prefix="/api/v1/backup", tags=["backup"])


@router.get("/status", response_model=BackupStatusResponse)
async def backup_status_endpoint() -> BackupStatusResponse:
    """Return active database size, sticker/attachment counts, and local rolling snapshots."""
    return await get_backup_status()


@router.post("/export")
async def export_backup_endpoint(
    include_secrets: Annotated[bool | None, Query()] = None,
    include_attachments: Annotated[bool | None, Query()] = None,
    body: Annotated[BackupExportRequest | None, Body()] = None,
) -> FileResponse:
    """Stream a freshly built `.zip` backup archive and clean up temporary files afterwards."""
    eff_secrets = (
        include_secrets
        if include_secrets is not None
        else (body.include_secrets if body is not None else True)
    )
    eff_attachments = (
        include_attachments
        if include_attachments is not None
        else (body.include_attachments if body is not None else False)
    )
    try:
        zip_path, download_name = await build_backup_zip_file(
            include_secrets=eff_secrets,
            include_attachments=eff_attachments,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"建立備份壓縮檔失敗：{exc}") from exc

    return FileResponse(
        path=zip_path,
        filename=download_name,
        media_type="application/zip",
        background=BackgroundTask(cleanup_temp_backup_zip, zip_path),
    )


@router.post("/snapshot", response_model=SnapshotInfo)
async def create_snapshot_endpoint() -> SnapshotInfo:
    """Manually trigger an immediate local SQLite hot snapshot."""
    snap = await run_daily_auto_snapshot(retention=DEFAULT_RETENTION_COUNT, force=True)
    if snap is None:
        raise HTTPException(status_code=404, detail="找不到運作中的資料庫，無法建立快照。")
    return snap


@router.post("/restore", response_model=RestoreResponse)
async def restore_upload_endpoint(file: Annotated[UploadFile, File()]) -> RestoreResponse:
    """Upload a `.zip` or `.db` backup file and restore safely with pre-restore snapshot."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_RESTORE_UPLOAD_BYTES:
            raise HTTPException(status_code=400, detail="備份檔案超過 250 MB 安全上限。")
        chunks.append(chunk)
    raw_bytes = b"".join(chunks)
    try:
        return await restore_backup_archive(raw_bytes, file.filename or "backup.zip")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"還原過程發生檔案存取錯誤：{exc}") from exc


@router.post("/snapshots/{filename:path}/restore", response_model=RestoreResponse)
async def restore_snapshot_endpoint(filename: str) -> RestoreResponse:
    """One-click restore from an existing local rolling snapshot under `data/backups/`."""
    try:
        return await restore_from_local_snapshot(filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"快照還原失敗：{exc}") from exc
