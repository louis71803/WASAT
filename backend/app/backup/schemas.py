"""Pydantic v2 schemas for W.A.S.A.T. backup, rolling snapshots, and restore endpoints."""

from typing import Literal

from pydantic import BaseModel, Field


class SnapshotInfo(BaseModel):
    """Metadata for a single local SQLite snapshot file under `data/backups/`."""

    filename: str
    size_bytes: int = Field(ge=0)
    created_at: str
    kind: Literal["auto", "pre_restore"]


class BackupStatusResponse(BaseModel):
    """Summary of active database size, media assets, and local rolling snapshots."""

    db_size_bytes: int = Field(ge=0)
    stickers_count: int = Field(ge=0)
    stickers_size_bytes: int = Field(ge=0)
    attachments_count: int = Field(ge=0)
    attachments_size_bytes: int = Field(ge=0)
    snapshots: list[SnapshotInfo] = Field(default_factory=list)
    retention_count: int = Field(default=7, ge=1)


class BackupExportRequest(BaseModel):
    """Optional JSON body controlling what gets packed into the exported `.zip` archive."""

    include_secrets: bool = True
    include_attachments: bool = False


class RestoreResponse(BaseModel):
    """Outcome of restoring a `.zip` or `.db` backup archive."""

    ok: bool
    pre_restore_snapshot: str
    restored_stickers: int = Field(default=0, ge=0)
    restored_attachments: int = Field(default=0, ge=0)
    secrets_decryptable: bool = True
    warning: str | None = None
    message: str
