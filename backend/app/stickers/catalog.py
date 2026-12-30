"""Three-track local sticker catalog CRUD, raw upload, and static directory sync."""

from __future__ import annotations

import json
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiosqlite

from app.stickers.schemas import StickerAssetItem
from app.stickers.storage import (
    MAX_STICKER_UPLOAD_BYTES,
    MIME_TO_EXT,
    SUPPORTED_STICKER_EXTS,
    clean_str_list,
    get_static_stickers_root,
    get_stickers_data_root,
    parse_filename_tokens,
    resolve_collected_sticker_path,
    resolve_sticker_disk_path,
    row_to_sticker_item,
    set_static_stickers_root_override,
    set_stickers_dir_override,
    utc_now_iso,
)

__all__ = [
    "MAX_STICKER_UPLOAD_BYTES",
    "SUPPORTED_STICKER_EXTS",
    "collect_meme_from_attachment",
    "delete_sticker",
    "get_static_stickers_root",
    "get_sticker_by_id",
    "get_stickers_data_root",
    "list_stickers",
    "parse_filename_tokens",
    "resolve_collected_sticker_path",
    "resolve_sticker_disk_path",
    "save_uploaded_sticker",
    "set_static_stickers_root_override",
    "set_stickers_dir_override",
    "sync_static_sticker_dirs",
    "update_sticker",
]


async def collect_meme_from_attachment(
    db: aiosqlite.Connection,
    *,
    attachment_id: int,
    src_abs_path: Path,
    filename: str,
    mime_type: str,
    tags: list[str],
    moods: list[str],
) -> dict[str, Any] | None:
    """Copy original meme file untouched into `data/stickers/collected/YYYY-MM/` (zero censorship)."""
    if not src_abs_path.exists() or not src_abs_path.is_file():
        return None
    fn_tags, fn_moods = parse_filename_tokens(filename)
    clean_tags = clean_str_list([*tags, *fn_tags])
    clean_moods = clean_str_list([*moods, *fn_moods], lower=True)

    existing = await (
        await db.execute("SELECT * FROM sticker_assets WHERE origin_attachment_id = ? LIMIT 1", (attachment_id,))
    ).fetchone()
    if existing is not None:
        old_tags = json.loads(str(existing["tags_json"] or "[]"))
        old_moods = json.loads(str(existing["moods_json"] or "[]"))
        merged_tags = clean_str_list([*old_tags, *clean_tags])
        merged_moods = clean_str_list([*old_moods, *clean_moods], lower=True)
        await db.execute(
            "UPDATE sticker_assets SET tags_json = ?, moods_json = ? WHERE id = ?",
            (json.dumps(merged_tags, ensure_ascii=False), json.dumps(merged_moods, ensure_ascii=False), existing["id"]),
        )
        await db.commit()
        refreshed = await (await db.execute("SELECT * FROM sticker_assets WHERE id = ?", (existing["id"],))).fetchone()
        return row_to_sticker_item(refreshed).model_dump() if refreshed else None

    ext = src_abs_path.suffix.lower()
    if ext not in SUPPORTED_STICKER_EXTS:
        ext = MIME_TO_EXT.get((mime_type or "").lower(), ".jpg")
    final_mime = SUPPORTED_STICKER_EXTS.get(ext, mime_type or "image/jpeg")
    month_dir = datetime.now(UTC).strftime("%Y-%m")
    storage_rel = f"stickers/collected/{month_dir}/{uuid.uuid4().hex}{ext}"
    dst_path = resolve_collected_sticker_path(storage_rel)
    if dst_path is None:
        return None
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_abs_path, dst_path)

    cur = await db.execute(
        """
        INSERT INTO sticker_assets (
            source, filename, mime_type, storage_path, tags_json, moods_json,
            origin_attachment_id, use_count, last_used_at, enabled, created_at
        ) VALUES ('collected', ?, ?, ?, ?, ?, ?, 0, NULL, 1, ?)
        """,
        (
            Path(filename or dst_path.name).name, final_mime, storage_rel,
            json.dumps(clean_tags, ensure_ascii=False), json.dumps(clean_moods, ensure_ascii=False),
            attachment_id, utc_now_iso(),
        ),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM sticker_assets WHERE id = ?", (cur.lastrowid,))).fetchone()
    return row_to_sticker_item(row).model_dump() if row else None


async def save_uploaded_sticker(
    db: aiosqlite.Connection,
    *,
    filename: str,
    raw_bytes: bytes,
    content_type: str | None = None,
    tags: list[str] | None = None,
    moods: list[str] | None = None,
) -> StickerAssetItem:
    """Save a directly uploaded sticker/meme untouched into `data/stickers/collected/`."""
    if not raw_bytes:
        raise ValueError("上傳的圖片檔案為空。")
    if len(raw_bytes) > MAX_STICKER_UPLOAD_BYTES:
        raise ValueError("單張貼圖／梗圖超過 10 MB 上限。")
    clean_name = Path(filename or "sticker.webp").name.strip() or "sticker.webp"
    ext = Path(clean_name).suffix.lower()
    norm_ct = (content_type or "").split(";")[0].strip().lower()
    if ext not in SUPPORTED_STICKER_EXTS:
        ext = MIME_TO_EXT.get(norm_ct, "")
    if ext not in SUPPORTED_STICKER_EXTS:
        raise ValueError("不支援的圖片格式，請上傳 WebP、PNG、JPEG 或 GIF。")
    mime = SUPPORTED_STICKER_EXTS[ext]

    fn_tags, fn_moods = parse_filename_tokens(clean_name)
    final_tags = clean_str_list([*(tags or []), *fn_tags])
    final_moods = clean_str_list([*(moods or []), *fn_moods], lower=True)
    month_dir = datetime.now(UTC).strftime("%Y-%m")
    storage_rel = f"stickers/collected/{month_dir}/{uuid.uuid4().hex}{ext}"
    dst_path = resolve_collected_sticker_path(storage_rel)
    if dst_path is None:
        raise ValueError("無法解析貼圖儲存路徑。")
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    dst_path.write_bytes(raw_bytes)

    cur = await db.execute(
        """
        INSERT INTO sticker_assets (
            source, filename, mime_type, storage_path, tags_json, moods_json,
            origin_attachment_id, use_count, last_used_at, enabled, created_at
        ) VALUES ('collected', ?, ?, ?, ?, ?, NULL, 0, NULL, 1, ?)
        """,
        (clean_name, mime, storage_rel, json.dumps(final_tags, ensure_ascii=False), json.dumps(final_moods, ensure_ascii=False), utc_now_iso()),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM sticker_assets WHERE id = ?", (cur.lastrowid,))).fetchone()
    assert row is not None
    return row_to_sticker_item(row)


async def sync_static_sticker_dirs(db: aiosqlite.Connection) -> int:
    """Scan `official/` and `custom/` static sticker folders and sync idempotently into SQLite."""
    static_root = get_static_stickers_root()
    discovered: dict[str, tuple[str, str, str, list[str], list[str]]] = {}
    for source in ("official", "custom"):
        folder = static_root / source
        if not folder.exists() or not folder.is_dir():
            continue
        for file_path in sorted(folder.iterdir()):
            if not file_path.is_file() or file_path.name.startswith("."):
                continue
            ext = file_path.suffix.lower()
            if ext not in SUPPORTED_STICKER_EXTS:
                continue
            storage_path = f"/assets/stickers/{source}/{file_path.name}"
            tags, moods = parse_filename_tokens(file_path.name)
            discovered[storage_path] = (source, file_path.name, SUPPORTED_STICKER_EXTS[ext], tags, moods)

    rows = await (await db.execute("SELECT id, storage_path FROM sticker_assets WHERE source IN ('official', 'custom')")).fetchall()
    existing_paths = {str(r["storage_path"]): int(r["id"]) for r in rows}

    changed = 0
    for stale_path, stale_id in existing_paths.items():
        if stale_path not in discovered:
            await db.execute("DELETE FROM sticker_assets WHERE id = ?", (stale_id,))
            changed += 1

    now_iso = utc_now_iso()
    for storage_path, (source, fname, mime, tags, moods) in discovered.items():
        if storage_path not in existing_paths:
            await db.execute(
                """
                INSERT OR IGNORE INTO sticker_assets (
                    source, filename, mime_type, storage_path, tags_json, moods_json,
                    origin_attachment_id, use_count, last_used_at, enabled, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, NULL, 0, NULL, 1, ?)
                """,
                (source, fname, mime, storage_path, json.dumps(tags, ensure_ascii=False), json.dumps(moods, ensure_ascii=False), now_iso),
            )
            changed += 1
    if changed:
        await db.commit()
    return len(discovered)


async def list_stickers(
    db: aiosqlite.Connection,
    *,
    source: str | None = None,
    enabled_only: bool = False,
) -> list[StickerAssetItem]:
    """List stored sticker assets optionally filtered by source or enabled flag."""
    clauses: list[str] = []
    params: list[Any] = []
    if source:
        clauses.append("source = ?")
        params.append(source)
    if enabled_only:
        clauses.append("enabled = 1")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = await (await db.execute(f"SELECT * FROM sticker_assets {where} ORDER BY id DESC", params)).fetchall()
    return [row_to_sticker_item(r) for r in rows]


async def get_sticker_by_id(db: aiosqlite.Connection, sticker_id: int) -> StickerAssetItem | None:
    """Fetch a single sticker asset by primary key."""
    row = await (await db.execute("SELECT * FROM sticker_assets WHERE id = ?", (sticker_id,))).fetchone()
    return row_to_sticker_item(row) if row else None


async def update_sticker(
    db: aiosqlite.Connection,
    sticker_id: int,
    *,
    tags: list[str] | None = None,
    moods: list[str] | None = None,
    enabled: bool | None = None,
) -> StickerAssetItem | None:
    """Update sticker tags, moods, or enabled flag."""
    if await get_sticker_by_id(db, sticker_id) is None:
        return None
    updates: list[str] = []
    params: list[Any] = []
    if tags is not None:
        updates.append("tags_json = ?")
        params.append(json.dumps(clean_str_list(tags), ensure_ascii=False))
    if moods is not None:
        updates.append("moods_json = ?")
        params.append(json.dumps(clean_str_list(moods, lower=True), ensure_ascii=False))
    if enabled is not None:
        updates.append("enabled = ?")
        params.append(1 if enabled else 0)
    if updates:
        await db.execute(f"UPDATE sticker_assets SET {', '.join(updates)} WHERE id = ?", [*params, sticker_id])
        await db.commit()
    return await get_sticker_by_id(db, sticker_id)


async def delete_sticker(db: aiosqlite.Connection, sticker_id: int) -> bool:
    """Delete a sticker asset row and unlink its disk file when source == 'collected'."""
    row = await (await db.execute("SELECT source, storage_path FROM sticker_assets WHERE id = ?", (sticker_id,))).fetchone()
    if not row:
        return False
    if str(row["source"]) == "collected":
        disk_path = resolve_collected_sticker_path(str(row["storage_path"]))
        if disk_path is not None and disk_path.exists() and disk_path.is_file():
            disk_path.unlink(missing_ok=True)
    await db.execute("DELETE FROM sticker_assets WHERE id = ?", (sticker_id,))
    await db.commit()
    return True
