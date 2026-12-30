"""Path resolution, token parsing, and row mapping helpers for local sticker storage."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import aiosqlite

from app.core.database import get_active_db_path
from app.stickers.schemas import StickerAssetItem

SUPPORTED_STICKER_EXTS: dict[str, str] = {
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
}
MIME_TO_EXT: dict[str, str] = {
    "image/webp": ".webp",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/gif": ".gif",
}
KNOWN_MOOD_TOKENS: frozenset[str] = frozenset(
    {
        "laugh", "happy", "unimpressed", "tsundere", "surprised", "yummy",
        "shy", "caring", "panic", "smug", "playful", "sad", "angry", "sleepy", "proud",
    }
)
MAX_STICKER_UPLOAD_BYTES = 10 * 1024 * 1024
_FILENAME_SPLIT_RE = re.compile(r"[_\-\s.,]+")

_collected_dir_override: Path | None = None
_static_root_override: Path | None = None


def set_stickers_dir_override(path: Path | None) -> None:
    """Override runtime `data/stickers/` root (used in tests for tmp_path isolation)."""
    global _collected_dir_override
    _collected_dir_override = path


def set_static_stickers_root_override(path: Path | None) -> None:
    """Override `frontend/public/assets/stickers/` root (used in tests)."""
    global _static_root_override
    _static_root_override = path


def get_stickers_data_root() -> Path:
    """Return physical root for runtime collected stickers (`data/stickers/`)."""
    if _collected_dir_override is not None:
        return _collected_dir_override
    return get_active_db_path().parent / "stickers"


def get_static_stickers_root() -> Path:
    """Return physical root for static `official/` and `custom/` sticker directories."""
    if _static_root_override is not None:
        return _static_root_override
    return Path(__file__).resolve().parents[3] / "frontend" / "public" / "assets" / "stickers"


def resolve_collected_sticker_path(storage_path: str) -> Path | None:
    """Resolve `stickers/collected/...` safely inside `data/stickers/` (anti path-traversal)."""
    clean = (storage_path or "").strip().lstrip("/")
    if not clean:
        return None
    rel = clean.removeprefix("stickers/")
    root = get_stickers_data_root().resolve()
    try:
        target = (root / Path(rel)).resolve()
    except (OSError, ValueError):
        return None
    if not target.is_relative_to(root):
        return None
    return target


def resolve_sticker_disk_path(source: str, storage_path: str) -> Path | None:
    """Resolve local disk path for any local sticker source (`collected`, `custom`, `official`)."""
    if source == "collected":
        return resolve_collected_sticker_path(storage_path)
    if source in ("custom", "official"):
        prefix = "/assets/stickers/"
        clean = (storage_path or "").strip()
        if not clean.startswith(prefix):
            return None
        rel = clean[len(prefix):]
        root = get_static_stickers_root().resolve()
        try:
            target = (root / Path(rel)).resolve()
        except (OSError, ValueError):
            return None
        if not target.is_relative_to(root):
            return None
        return target
    return None


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_str_list(items: list[str] | None, *, lower: bool = False) -> list[str]:
    """Deduplicate and normalize up to 20 short keyword/mood tokens."""
    result: list[str] = []
    seen: set[str] = set()
    for raw in items or []:
        val = str(raw or "").strip()
        if lower:
            val = val.lower()
        if val and val not in seen:
            seen.add(val)
            result.append(val[:40])
        if len(result) >= 20:
            break
    return result


def parse_filename_tokens(filename: str) -> tuple[list[str], list[str]]:
    """Split stem on `_`, `-`, whitespace into (tags, moods)."""
    stem = Path(filename).stem
    raw_tokens = [t.strip() for t in _FILENAME_SPLIT_RE.split(stem) if t.strip()]
    tags = clean_str_list(raw_tokens)
    moods = clean_str_list([t.lower() for t in raw_tokens if t.lower() in KNOWN_MOOD_TOKENS], lower=True)
    return tags, moods


def row_to_sticker_item(row: aiosqlite.Row) -> StickerAssetItem:
    """Convert a `sticker_assets` SQLite row into a StickerAssetItem."""
    sid = int(row["id"])
    source = str(row["source"])
    storage_path = str(row["storage_path"])
    url = f"/api/v1/stickers/{sid}/file" if source == "collected" else storage_path
    try:
        tags = [str(x) for x in json.loads(str(row["tags_json"] or "[]")) if str(x).strip()]
    except (json.JSONDecodeError, TypeError):
        tags = []
    try:
        moods = [str(x) for x in json.loads(str(row["moods_json"] or "[]")) if str(x).strip()]
    except (json.JSONDecodeError, TypeError):
        moods = []
    return StickerAssetItem(
        id=sid,
        source=source,  # type: ignore[arg-type]
        filename=str(row["filename"]),
        mime_type=str(row["mime_type"]),
        storage_path=storage_path,
        url=url,
        tags=tags,
        moods=moods,
        origin_attachment_id=int(row["origin_attachment_id"]) if row["origin_attachment_id"] is not None else None,
        use_count=int(row["use_count"] or 0),
        last_used_at=str(row["last_used_at"]) if row["last_used_at"] is not None else None,
        enabled=bool(row["enabled"]),
        created_at=str(row["created_at"] or ""),
    )
