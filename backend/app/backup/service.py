"""Hot SQLite backup, zip archive builder, and rolling daily snapshot management."""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.backup.schemas import BackupStatusResponse, SnapshotInfo
from app.core.database import get_active_db_path

BACKUP_APP_VERSION = "0.22.0"
DEFAULT_RETENTION_COUNT = 7
PRE_RESTORE_RETENTION_COUNT = 3
_FORBIDDEN_SUFFIXES = frozenset({".key", ".pem"})
_FORBIDDEN_NAMES = frozenset({".env", ".env.local", ".wasat_secret.key", "mykey.py"})


def get_backups_dir() -> Path:
    return get_active_db_path().parent / "backups"


def get_stickers_collected_dir() -> Path:
    return get_active_db_path().parent / "stickers" / "collected"


def get_attachments_dir() -> Path:
    return get_active_db_path().parent / "attachments"


def _is_forbidden_secret_file(path: Path) -> bool:
    name = path.name.lower()
    return name in _FORBIDDEN_NAMES or name.startswith(".env.") or path.suffix.lower() in _FORBIDDEN_SUFFIXES


def _dir_file_stats(root: Path) -> tuple[int, int]:
    if not root.exists() or not root.is_dir():
        return 0, 0
    files = [p for p in root.rglob("*") if p.is_file() and not _is_forbidden_secret_file(p)]
    return len(files), sum(p.stat().st_size for p in files)


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def create_sqlite_hot_backup(src_db_path: Path, dst_db_path: Path) -> None:
    """Create a consistent WAL-safe hot SQLite snapshot via stdlib `sqlite3.Connection.backup`."""
    if not src_db_path.exists():
        raise FileNotFoundError(f"Source SQLite database not found: {src_db_path}")
    dst_db_path.parent.mkdir(parents=True, exist_ok=True)
    with (
        closing(sqlite3.connect(str(src_db_path), timeout=15.0)) as src_conn,
        closing(sqlite3.connect(str(dst_db_path), timeout=15.0)) as dst_conn,
    ):
        src_conn.backup(dst_conn)
        dst_conn.commit()


def scrub_secrets_from_backup_db(db_path: Path) -> None:
    """Strip encrypted secrets from a temporary backup copy without touching the live DB."""
    with closing(sqlite3.connect(str(db_path), timeout=15.0)) as conn:
        tables = {str(r[0]) for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "app_settings" in tables:
            conn.execute("DELETE FROM app_settings WHERE is_secret = 1")
        if "llm_providers" in tables:
            conn.execute("UPDATE llm_providers SET api_key_encrypted = ''")
        conn.commit()


def _snapshot_kind(filename: str) -> Literal["auto", "pre_restore"] | None:
    if filename.startswith("wasat-auto-") and filename.endswith(".db"):
        return "auto"
    if filename.startswith("pre-restore-") and filename.endswith(".db"):
        return "pre_restore"
    return None


def _file_to_snapshot_info(path: Path) -> SnapshotInfo | None:
    kind = _snapshot_kind(path.name)
    if kind is None or not path.is_file():
        return None
    st = path.stat()
    created_iso = datetime.fromtimestamp(st.st_mtime, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return SnapshotInfo(filename=path.name, size_bytes=st.st_size, created_at=created_iso, kind=kind)


def prune_snapshots_sync(
    backups_dir: Path, *, auto_retention: int = DEFAULT_RETENTION_COUNT, pre_restore_retention: int = PRE_RESTORE_RETENTION_COUNT
) -> None:
    """Retain only newest `auto_retention` auto snapshots and `pre_restore_retention` pre-restore ones."""
    if not backups_dir.exists() or not backups_dir.is_dir():
        return
    for kind, keep in (("auto", max(1, auto_retention)), ("pre_restore", max(1, pre_restore_retention))):
        matched = sorted(
            (p for p in backups_dir.iterdir() if p.is_file() and _snapshot_kind(p.name) == kind),
            key=lambda p: p.name,
            reverse=True,
        )
        for stale in matched[keep:]:
            stale.unlink(missing_ok=True)


def _list_local_snapshots_sync() -> list[SnapshotInfo]:
    backups_dir = get_backups_dir()
    if not backups_dir.exists() or not backups_dir.is_dir():
        return []
    items = [info for p in backups_dir.iterdir() if (info := _file_to_snapshot_info(p)) is not None]
    items.sort(key=lambda s: (s.created_at, s.filename), reverse=True)
    return items


def _get_backup_status_sync() -> BackupStatusResponse:
    db_path = get_active_db_path()
    db_size = db_path.stat().st_size if db_path.exists() and db_path.is_file() else 0
    s_cnt, s_size = _dir_file_stats(get_stickers_collected_dir())
    a_cnt, a_size = _dir_file_stats(get_attachments_dir())
    return BackupStatusResponse(
        db_size_bytes=db_size,
        stickers_count=s_cnt,
        stickers_size_bytes=s_size,
        attachments_count=a_cnt,
        attachments_size_bytes=a_size,
        snapshots=_list_local_snapshots_sync(),
        retention_count=DEFAULT_RETENTION_COUNT,
    )


def _pack_tree(zf: zipfile.ZipFile, root: Path, prefix: str) -> int:
    if not root.exists() or not root.is_dir():
        return 0
    count = 0
    for fpath in sorted(root.rglob("*")):
        if fpath.is_file() and not _is_forbidden_secret_file(fpath):
            zf.write(fpath, arcname=f"{prefix}/{fpath.relative_to(root).as_posix()}")
            count += 1
    return count


def _build_backup_zip_sync(*, include_secrets: bool, include_attachments: bool) -> tuple[Path, str]:
    now_utc = datetime.now(UTC)
    download_name = f"wasat-backup-{now_utc.strftime('%Y%m%d-%H%M%S')}.zip"
    tmp_dir = Path(tempfile.mkdtemp(prefix="wasat_backup_"))
    tmp_db, zip_path = tmp_dir / "wasat.db", tmp_dir / download_name
    try:
        create_sqlite_hot_backup(get_active_db_path(), tmp_db)
        if not include_secrets:
            scrub_secrets_from_backup_db(tmp_db)
        db_sha256 = _sha256_file(tmp_db)
        with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(tmp_db, arcname="wasat.db")
            stickers_count = _pack_tree(zf, get_stickers_collected_dir(), "stickers/collected")
            attachments_count = _pack_tree(zf, get_attachments_dir(), "attachments") if include_attachments else 0
            manifest = {
                "format_version": 1,
                "app_version": BACKUP_APP_VERSION,
                "created_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "include_secrets": include_secrets,
                "include_attachments": include_attachments,
                "db_sha256": db_sha256,
                "stickers_count": stickers_count,
                "attachments_count": attachments_count,
            }
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise
    finally:
        tmp_db.unlink(missing_ok=True)
    return zip_path, download_name


def cleanup_temp_backup_zip(zip_path: Path) -> None:
    shutil.rmtree(zip_path.parent, ignore_errors=True)


def _run_snapshot_sync(retention: int = DEFAULT_RETENTION_COUNT, *, force: bool = False, tz_name: str | None = None) -> SnapshotInfo | None:
    db_path = get_active_db_path()
    if not db_path.exists():
        return None
    backups_dir = get_backups_dir()
    backups_dir.mkdir(parents=True, exist_ok=True)
    try:
        tz = ZoneInfo(tz_name) if tz_name else UTC
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        tz = UTC
    now_local = datetime.now(tz)
    target = backups_dir / f"wasat-auto-{now_local.strftime('%Y%m%d')}.db"
    if not force and target.exists():
        prune_snapshots_sync(backups_dir, auto_retention=retention)
        return None
    if force and target.exists():
        target = backups_dir / f"wasat-auto-{now_local.strftime('%Y%m%d-%H%M%S')}.db"
    create_sqlite_hot_backup(db_path, target)
    prune_snapshots_sync(backups_dir, auto_retention=retention)
    return _file_to_snapshot_info(target)


async def get_backup_status() -> BackupStatusResponse:
    return await asyncio.to_thread(_get_backup_status_sync)


async def build_backup_zip_file(*, include_secrets: bool = True, include_attachments: bool = False) -> tuple[Path, str]:
    return await asyncio.to_thread(_build_backup_zip_sync, include_secrets=include_secrets, include_attachments=include_attachments)


async def run_daily_auto_snapshot(retention: int = DEFAULT_RETENTION_COUNT, *, force: bool = False, tz_name: str | None = None) -> SnapshotInfo | None:
    return await asyncio.to_thread(_run_snapshot_sync, retention=retention, force=force, tz_name=tz_name)
