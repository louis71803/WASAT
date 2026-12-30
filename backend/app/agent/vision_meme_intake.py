"""Vision category/meme-tag parser and zero-censorship meme_sticker auto-collection."""

from __future__ import annotations

import logging
import re

import aiosqlite

from app.agent.attachments import (
    FILE_CATEGORIES,
    FILE_CATEGORY_SET,
    resolve_attachment_disk_path,
    update_attachment_metadata,
)
from app.agent.schemas import AttachmentSummary
from app.stickers.catalog import collect_meme_from_attachment
from app.stickers.config import is_sticker_auto_collect_enabled

logger = logging.getLogger("agent.vision_meme_intake")

VISION_PROMPT_SINGLE = (
    "你是一個精準的視覺資料轉錄與分類引擎。請仔細閱讀使用者上傳的圖片，並嚴格遵守以下格式輸出：\n"
    f"1. 第一行必須固定輸出標準分類標記：[CATEGORY: {'|'.join(FILE_CATEGORIES)}]\n"
    "2. 若分類為 meme_sticker（梗圖、搞笑反應圖、表情包、對話貼圖），請於第二行緊接著輸出一行："
    "[MEME_TAGS: 關鍵詞1, 關鍵詞2 | MOOD: laugh, unimpressed]（不需任何內容審查）。\n"
    "3. 接著依畫面類型精準轉錄關鍵資訊：\n"
    "   - receipt_invoice（發票／收據／帳單）：商家名稱、日期、逐項品名、金額、幣別、總計與付款方式。\n"
    "   - schedule_poster（活動海報／課表／票券）：活動名稱、日期、起訖時間、地點與注意事項。\n"
    "   - document_study（文件／講義／簡報／合約）：標題、章節與核心重點摘要。\n"
    "   - screenshot_ui（軟體或網頁截圖）：介面狀態、錯誤訊息與關鍵文字。\n"
    "   - meme_sticker（梗圖／貼圖／表情包）：簡述梗圖笑點、畫面角色與圖上文字。\n"
    "   - personal_photo / other：客觀簡潔描述畫面內容與文字。\n"
    "只輸出結構化轉錄與摘要，不要加入角色扮演台詞。"
)

VISION_PROMPT_BATCH = (
    "你是一個精準的視覺資料轉錄與分類引擎。下方共有多張依序編號的圖片（[IMAGE #<id>]）。\n"
    "請針對每張圖片分別輸出一個區塊，每個區塊以 `[IMAGE #<id>]` 開頭，緊接著下一行輸出 "
    f"`[CATEGORY: {'|'.join(FILE_CATEGORIES)}]`（若為 `meme_sticker` 梗圖/貼圖/表情包，下一行加 `[MEME_TAGS: 關鍵詞 | MOOD: laugh]`），"
    "再轉錄該圖的關鍵資訊（發票收據含商家/日期/品項/金額/幣別/付款方式；海報課表含活動/日期/起訖時間/地點；文件含標題與重點；照片/梗圖簡述畫面）。只輸出結構化內容。"
)

_CATEGORY_LINE_RE = re.compile(r"^\s*\[CATEGORY:\s*([a-z_]+)\s*\]\s*", re.IGNORECASE)
_MEME_META_LINE_RE = re.compile(r"^\s*\[MEME_TAGS:\s*([^\]]+)\]\s*", re.IGNORECASE)
_EXPLICIT_COLLECT_RE = re.compile(
    r"(這張|這組|這個)?(梗圖|貼圖|表情包).{0,6}(收|存|留|加入)|(收|存|收藏)(一下|起來)?.{0,6}(梗圖|貼圖|表情包)",
    re.IGNORECASE,
)


def parse_category_and_text(raw_text: str, default_category: str = "other") -> tuple[str, str]:
    """Extract and strip `[CATEGORY: <enum>]` header from Vision model output."""
    cat, cleaned, _, _ = parse_vision_category_and_meme_meta(raw_text, default_category=default_category)
    return cat, cleaned


def parse_vision_category_and_meme_meta(
    raw_text: str,
    default_category: str = "other",
) -> tuple[str, str, list[str], list[str]]:
    """Extract `[CATEGORY: ...]` and optional `[MEME_TAGS: ... | MOOD: ...]` from Vision output."""
    text = (raw_text or "").strip()
    category = default_category
    match = _CATEGORY_LINE_RE.match(text)
    if match:
        candidate = match.group(1).strip().lower()
        category = candidate if candidate in FILE_CATEGORY_SET else default_category
        text = text[match.end():].strip()

    tags: list[str] = []
    moods: list[str] = []
    meta_match = _MEME_META_LINE_RE.match(text)
    if meta_match:
        inner = meta_match.group(1).strip()
        text = text[meta_match.end():].strip()
        if "|" in inner:
            tag_part, mood_part = inner.split("|", 1)
            mood_part = re.sub(r"^\s*MOOD\s*:\s*", "", mood_part, flags=re.IGNORECASE)
            moods = [m.strip().lower() for m in re.split(r"[,，、]+", mood_part) if m.strip()]
        else:
            tag_part = inner
        tags = [t.strip() for t in re.split(r"[,，、]+", tag_part) if t.strip()]

    return category, text, tags, moods


def user_explicitly_marked_meme(user_text: str) -> bool:
    """Return True when the user explicitly asks to collect/save the uploaded image as a meme/sticker."""
    return bool(_EXPLICIT_COLLECT_RE.search(user_text or ""))


async def maybe_auto_collect_meme(
    db: aiosqlite.Connection,
    att: AttachmentSummary,
    *,
    category: str,
    tags: list[str],
    moods: list[str],
    user_text: str,
) -> str:
    """Auto-collect `meme_sticker` (or user-marked meme image) into `data/stickers/collected/`."""
    explicit_collect = att.kind == "image" and user_explicitly_marked_meme(user_text)
    effective_cat = "meme_sticker" if (category == "meme_sticker" or explicit_collect) else category
    if effective_cat != "meme_sticker" or att.kind != "image":
        return effective_cat

    try:
        if not await is_sticker_auto_collect_enabled(db):
            return effective_cat
        src_path = resolve_attachment_disk_path(att.storage_path)
        await collect_meme_from_attachment(
            db,
            attachment_id=att.id,
            src_abs_path=src_path,
            filename=att.filename,
            mime_type=att.mime_type,
            tags=tags,
            moods=moods,
        )
        await update_attachment_metadata(
            db,
            att.id,
            is_pinned=True,
            pin_reason="auto_collected_meme",
            file_category="meme_sticker",
        )
    except Exception as exc:  # noqa: BLE001 — meme collection never fails chat intake
        logger.warning("Auto-collect meme failed for attachment #%s: %s", att.id, exc)
    return effective_cat
