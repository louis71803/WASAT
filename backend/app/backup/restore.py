"""Safe backup restore with Zip-Slip guard, SQLite verification, pre-restore snapshot, and key check."""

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
from pathlib import Path, PurePosixPath, PureWindowsPath

from app.backup.schemas import RestoreResponse
from app.backup.service import (
    PRE_RESTORE_RETENTION_COUNT,
    create_sqlite_hot_backup,
    get_attachments_dir,
    get_backups_dir,
    get_stickers_collected_dir,
    prune_snapshots_sync,
)
from app.core.database import get_active_db_path, init_db
from app.core.locks import CONSOLIDATION_LOCK
from app.core.security import decrypt_secret

MAX_RESTORE_UPLOAD_BYTES = 250 * 1024 * 1024
SQLITE_MAGIC = b"SQLite format 3\x00"
REQUIRED_CORE_TABLES = frozenset({"app_settings", "personas", "conversations", "messages"})
SECRET_WARNING_MSG = (
    "資料已安全還原！因本機加密金鑰不同，部分 API Key 無法解密，請至系統設定重新填入即可正常使用。"
)


def _validate_zip_member_path(member_name: str, extract_root: Path) -> Path:
    raw = member_name.strip()
    if not raw or raw.startswith(("/", "\\")):
        raise ValueError(f"不安全的壓縮檔路徑：{member_name}")
    if ".." in PurePosixPath(raw).parts or ".." in PureWindowsPath(raw).parts:
        raise ValueError(f"偵測到路徑穿越攻擊，已拒絕還原：{member_name}")
    root_resolved = extract_root.resolve()
    target = (root_resolved / Path(raw.replace("\\", "/"))).resolve()
    if not target.is_relative_to(root_resolved):
        raise ValueError(f"壓縮檔成員超出安全目錄範圍：{member_name}")
    return target


def _safe_extract_zip(zip_path: Path, extract_root: Path) -> Path:
    try:
        with zipfile.ZipFile(zip_path, mode="r") as zf:
            for info in zf.infolist():
                target = _validate_zip_member_path(info.filename, extract_root)
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
    except zipfile.BadZipFile as exc:
        raise ValueError("無法解析 .zip 壓縮檔，檔案可能已損毀或格式不正確。") from exc

    db_file = extract_root / "wasat.db"
    if not db_file.is_file():
        raise ValueError("備份壓縮檔內缺少核心資料庫 wasat.db。")
    manifest_file = extract_root / "manifest.json"
    if manifest_file.is_file():
        try:
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("備份檔內的 manifest.json 無法解析。") from exc
        expected_sha = str(manifest.get("db_sha256") or "").strip().lower()
        if expected_sha:
            hasher = hashlib.sha256()
            with db_file.open("rb") as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                    hasher.update(chunk)
            if hasher.hexdigest().lower() != expected_sha:
                raise ValueError("wasat.db 校驗碼 (SHA-256) 與 manifest.json 不符，檔案可能已損毀。")
    return db_file


def _verify_sqlite_database(db_path: Path) -> None:
    with db_path.open("rb") as fh:
        if fh.read(len(SQLITE_MAGIC)) != SQLITE_MAGIC:
            raise ValueError("檔案不是有效的 SQLite 3 資料庫。")
    try:
        with closing(sqlite3.connect(str(db_path), timeout=10.0)) as conn:
            chk = conn.execute("PRAGMA integrity_check;").fetchone()
            if not chk or str(chk[0]).strip().lower() != "ok":
                raise ValueError("SQLite 資料庫完整性檢查未通過，已中止還原。")
            tables = {str(r[0]) for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"SQLite 資料庫讀取失敗或已損毀：{exc}") from exc
    missing = REQUIRED_CORE_TABLES - tables
    if missing:
        raise ValueError(f"資料庫缺少 W.A.S.A.T. 必要核心資料表：{', '.join(sorted(missing))}")


def _sync_media_tree(src_root: Path, dst_root: Path) -> int:
    if not src_root.exists() or not src_root.is_dir():
        return 0
    dst_root.mkdir(parents=True, exist_ok=True)
    dst_resolved = dst_root.resolve()
    restored = 0
    for item in src_root.rglob("*"):
        if not item.is_file():
            continue
        target = (dst_root / item.relative_to(src_root)).resolve()
        if target.is_relative_to(dst_resolved):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            restored += 1
    return restored


def _check_secrets_decryptable_sync(db_path: Path) -> bool:
    with closing(sqlite3.connect(str(db_path), timeout=10.0)) as conn:
        for (val,) in conn.execute("SELECT value FROM app_settings WHERE is_secret = 1 AND TRIM(value) != ''"):
            if not decrypt_secret(str(val)):
                return False
        tables = {str(r[0]) for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "llm_providers" in tables:
            for (enc,) in conn.execute("SELECT api_key_encrypted FROM llm_providers WHERE TRIM(api_key_encrypted) != ''"):
                if not decrypt_secret(str(enc)):
                    return False
    return True


def _prepare_restore_staging_sync(raw_bytes: bytes, filename: str, staging_dir: Path) -> tuple[Path, Path | None, Path | None]:
    if not raw_bytes:
        raise ValueError("上傳的備份檔案為空。")
    if len(raw_bytes) > MAX_RESTORE_UPLOAD_BYTES:
        raise ValueError("備份檔案超過 250 MB 安全上限。")
    suffix = Path(filename or "").suffix.lower()
    if suffix not in (".zip", ".db"):
        raise ValueError("僅支援還原 .zip 完整備份或 .db 資料庫快照檔案。")
    if suffix == ".db":
        candidate_db = staging_dir / "wasat.db"
        candidate_db.write_bytes(raw_bytes)
        _verify_sqlite_database(candidate_db)
        return candidate_db, None, None
    upload_zip = staging_dir / "upload.zip"
    upload_zip.write_bytes(raw_bytes)
    extract_root = staging_dir / "extracted"
    extract_root.mkdir(parents=True, exist_ok=True)
    candidate_db = _safe_extract_zip(upload_zip, extract_root)
    _verify_sqlite_database(candidate_db)
    s_src, a_src = extract_root / "stickers" / "collected", extract_root / "attachments"
    return candidate_db, s_src if s_src.is_dir() else None, a_src if a_src.is_dir() else None


def _apply_restore_sync(candidate_db: Path, stickers_src: Path | None, att_src: Path | None) -> tuple[str, int, int]:
    active_db, backups_dir = get_active_db_path(), get_backups_dir()
    backups_dir.mkdir(parents=True, exist_ok=True)
    pre_name = f"pre-restore-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.db"
    if active_db.exists():
        create_sqlite_hot_backup(active_db, backups_dir / pre_name)
        prune_snapshots_sync(backups_dir, pre_restore_retention=PRE_RESTORE_RETENTION_COUNT)
    else:
        pre_name = ""
    create_sqlite_hot_backup(candidate_db, active_db)
    return (
        pre_name,
        _sync_media_tree(stickers_src, get_stickers_collected_dir()) if stickers_src else 0,
        _sync_media_tree(att_src, get_attachments_dir()) if att_src else 0,
    )


async def restore_backup_archive(raw_bytes: bytes, filename: str) -> RestoreResponse:
    """Safely validate and restore a `.zip` or `.db` backup into the live W.A.S.A.T. instance."""
    with tempfile.TemporaryDirectory(prefix="wasat_restore_") as tmp_name:
        candidate_db, stickers_src, att_src = await asyncio.to_thread(
            _prepare_restore_staging_sync, raw_bytes, filename, Path(tmp_name)
        )
        async with CONSOLIDATION_LOCK:
            pre_name, restored_stickers, restored_attachments = await asyncio.to_thread(
                _apply_restore_sync, candidate_db, stickers_src, att_src
            )
            await init_db()
            secrets_ok = await asyncio.to_thread(_check_secrets_decryptable_sync, get_active_db_path())
    warning = None if secrets_ok else SECRET_WARNING_MSG
    return RestoreResponse(
        ok=True,
        pre_restore_snapshot=pre_name,
        restored_stickers=restored_stickers,
        restored_attachments=restored_attachments,
        secrets_decryptable=secrets_ok,
        warning=warning,
        message=warning or "資料已安全還原完成！建議重新整理頁面以載入最新狀態。",
    )


async def restore_from_local_snapshot(filename: str) -> RestoreResponse:
    """Restore from a validated snapshot filename inside `data/backups/`."""
    clean = (filename or "").strip()
    if not clean or "/" in clean or "\\" in clean or ".." in clean or Path(clean).name != clean or not clean.endswith(".db"):
        raise ValueError("無效的本地快照檔名，已拒絕存取。")
    backups_root = get_backups_dir().resolve()
    target = (backups_root / clean).resolve()
    if not target.is_relative_to(backups_root):
        raise ValueError("快照路徑超出安全備份目錄。")
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"找不到指定的本機快照：{clean}")
    return await restore_backup_archive(await asyncio.to_thread(target.read_bytes), clean)
