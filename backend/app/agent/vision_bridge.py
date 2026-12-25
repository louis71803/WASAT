"""Option C golden hybrid multimodal vision bridge & batched PDF reader."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

import aiosqlite

from app.agent.attachments import (
    FILE_CATEGORIES,
    FILE_CATEGORY_SET,
    encode_image_file_as_data_uri,
    extract_pdf_payload,
    resolve_attachment_disk_path,
    update_attachment_extraction,
)
from app.agent.schemas import AttachmentSummary
from app.llm.base import LLMConfigurationError, Message
from app.llm.factory import get_llm_client_for_role
from app.llm.roles import resolve_role_endpoint

logger = logging.getLogger("agent.vision_bridge")

VISION_BATCH_SIZE = 4
MAX_FAST_PATH_IMAGES = 4
MAX_COMBINED_ATTACHMENT_CHARS = 24_000
TRUNCATION_NOTICE = "\n[…內容過長已精簡截斷，可指定單份檔案或頁碼追問]"
_CATEGORY_LINE_RE = re.compile(r"^\s*\[CATEGORY:\s*([a-z_]+)\s*\]\s*", re.IGNORECASE)
_IMAGE_SECTION_RE = re.compile(r"(?:^|\n)\s*\[IMAGE\s*#(\d+)[^\]]*\]\s*", re.IGNORECASE)

EMPTY_TEXT_INTENT_PROMPT = (
    "使用者傳送了以下圖片／文件附件，請判別內容：若是發票／消費收據請主動準備記帳草稿，"
    "若是活動海報／課表請詢問或協助排程，其餘請自然回應。"
)

_VISION_PROMPT_SINGLE = (
    "你是一個精準的視覺資料轉錄與分類引擎。請仔細閱讀使用者上傳的圖片，並嚴格遵守以下格式輸出：\n"
    f"1. 第一行必須固定輸出標準分類標記：[CATEGORY: {'|'.join(FILE_CATEGORIES)}]\n"
    "2. 第二行起請依畫面類型精準轉錄關鍵資訊：\n"
    "   - receipt_invoice（發票／收據／帳單）：商家名稱、日期、逐項品名、金額、幣別、總計與付款方式。\n"
    "   - schedule_poster（活動海報／課表／票券）：活動名稱、日期、起訖時間、地點與注意事項。\n"
    "   - document_study（文件／講義／簡報／合約）：標題、章節與核心重點摘要。\n"
    "   - screenshot_ui（軟體或網頁截圖）：介面狀態、錯誤訊息與關鍵文字。\n"
    "   - personal_photo / other：客觀簡潔描述畫面內容與文字。\n"
    "只輸出結構化轉錄與摘要，不要加入角色扮演台詞。"
)

_VISION_PROMPT_BATCH = (
    "你是一個精準的視覺資料轉錄與分類引擎。下方共有多張依序編號的圖片（[IMAGE #<id>]）。\n"
    "請針對每張圖片分別輸出一個區塊，每個區塊以 `[IMAGE #<id>]` 開頭，緊接著下一行輸出 "
    f"`[CATEGORY: {'|'.join(FILE_CATEGORIES)}]`，再轉錄該圖的關鍵資訊（發票收據含商家/日期/品項/金額/幣別/付款方式；"
    "海報課表含活動/日期/起訖時間/地點；文件含標題與重點；照片簡述畫面）。只輸出結構化內容。"
)


@dataclass(slots=True)
class PreparedMultimodalTurn:
    """Output of preparing user text and bound attachments for the main Agent loop."""

    augmented_user_text: str
    inline_content_parts: list[dict[str, Any]] | None = None
    vision_used: bool = False
    direct_fast_path: bool = False


def parse_category_and_text(raw_text: str, default_category: str = "other") -> tuple[str, str]:
    """Extract and strip `[CATEGORY: <enum>]` header from Vision model output."""
    text = (raw_text or "").strip()
    match = _CATEGORY_LINE_RE.match(text)
    if not match:
        return default_category, text
    candidate = match.group(1).strip().lower()
    category = candidate if candidate in FILE_CATEGORY_SET else default_category
    cleaned = text[match.end():].strip()
    return category, cleaned


def is_multimodal_tool_error(exc: Exception) -> bool:
    """Return True when a Fast Path LLM call fails with HTTP 400 rejecting multimodal + tools."""
    status_code = getattr(exc, "status_code", None)
    if status_code is not None and int(status_code) == 400:
        return True
    msg = str(exc).lower()
    return "400" in msg or "bad request" in msg or (
        "image" in msg and any(k in msg for k in ("unsupported", "not support", "tool", "invalid"))
    )


async def _call_vision_batch(
    db: aiosqlite.Connection,
    batch_items: list[tuple[int, str, str]],
) -> dict[int, tuple[str, str]]:
    """Run one Vision LLM call (tools=None) for 1..4 images and return {att_id: (category, text)}."""
    vision_llm = await get_llm_client_for_role(db, "vision")
    is_single = len(batch_items) == 1
    sys_prompt = _VISION_PROMPT_SINGLE if is_single else _VISION_PROMPT_BATCH

    parts: list[dict[str, Any]] = []
    for att_id, label, data_uri in batch_items:
        parts.append({"type": "text", "text": f"[IMAGE #{att_id}] 檔名：{label}"})
        parts.append({"type": "image_url", "image_url": {"url": data_uri}})

    messages = [
        Message(role="system", content=sys_prompt),
        Message(role="user", content="請辨識並結構化轉錄圖片內容。", content_parts=parts),
    ]
    resp = await vision_llm.chat(messages=messages, tools=None, temperature=0.2)
    raw_out = (resp.content or "").strip()

    if is_single:
        att_id = batch_items[0][0]
        return {att_id: parse_category_and_text(raw_out)}

    parsed: dict[int, tuple[str, str]] = {}
    matches = list(_IMAGE_SECTION_RE.finditer(raw_out))
    for i, m in enumerate(matches):
        att_id = int(m.group(1))
        end_pos = matches[i + 1].start() if i + 1 < len(matches) else len(raw_out)
        section_body = raw_out[m.end():end_pos].strip()
        parsed[att_id] = parse_category_and_text(section_body)

    if not parsed:
        fallback_cat, fallback_txt = parse_category_and_text(raw_out)
        for att_id, _, _ in batch_items:
            parsed[att_id] = (fallback_cat, fallback_txt)
    return parsed


async def _process_pdf_attachment(
    db: aiosqlite.Connection,
    att: AttachmentSummary,
) -> tuple[str, bool]:
    """Extract PDF text or run Vision on scanned PDF page images; persist extracted_text."""
    disk_path = resolve_attachment_disk_path(att.storage_path)
    payload = extract_pdf_payload(disk_path)
    page_tag = f"（第 {att.page_range} 頁）" if att.page_range else ""
    header = f"=== 文件 {att.filename}{page_tag} [附件 #{att.id}] ==="

    if payload.scanned_images_b64:
        vision_llm = await get_llm_client_for_role(db, "vision")
        parts: list[dict[str, Any]] = [
            {"type": "text", "text": f"這是一份掃描型 PDF（{att.filename}{page_tag}），共擷取 {len(payload.scanned_images_b64)} 頁圖片："}
        ]
        for idx, uri in enumerate(payload.scanned_images_b64[:VISION_BATCH_SIZE], start=1):
            parts.append({"type": "text", "text": f"第 {idx} 頁："})
            parts.append({"type": "image_url", "image_url": {"url": uri}})
        resp = await vision_llm.chat(
            messages=[
                Message(role="system", content=_VISION_PROMPT_SINGLE),
                Message(role="user", content="請辨識掃描 PDF 內容。", content_parts=parts),
            ],
            tools=None,
            temperature=0.2,
        )
        cat, clean_txt = parse_category_and_text(resp.content, default_category="document_study")
        final_txt = clean_txt or payload.note
        await update_attachment_extraction(db, att.id, extracted_text=final_txt, file_category=cat)
        return f"{header}\n[分類: {cat}]\n{final_txt}", True

    body = payload.text or payload.note or "（無法擷取文字內容）"
    await update_attachment_extraction(db, att.id, extracted_text=body)
    return f"{header}\n[分類: {att.file_category}]\n{body}", False


async def _is_same_vision_and_chat_model(db: aiosqlite.Connection) -> bool:
    vision_ep = await resolve_role_endpoint(db, "vision")
    chat_ep = await resolve_role_endpoint(db, "chat")
    return (
        vision_ep.base_url.strip().rstrip("/") == chat_ep.base_url.strip().rstrip("/")
        and vision_ep.model.strip() == chat_ep.model.strip()
    )


def apply_attachment_text_budget(
    notes: list[str],
    max_total_chars: int = MAX_COMBINED_ATTACHMENT_CHARS,
) -> list[str]:
    """Fairly truncate combined attachment notes when their total length exceeds the safe budget."""
    if not notes:
        return []
    sep_overhead = 2 * max(0, len(notes) - 1)
    available = max(0, max_total_chars - sep_overhead)
    if sum(len(n) for n in notes) <= available:
        return notes

    remaining = set(range(len(notes)))
    budget_left = available
    kept: dict[int, str] = {}
    while remaining:
        fair_share = budget_left // len(remaining)
        short_idxs = [i for i in remaining if len(notes[i]) <= fair_share]
        if not short_idxs:
            break
        for i in short_idxs:
            kept[i] = notes[i]
            budget_left -= len(notes[i])
            remaining.remove(i)

    if remaining:
        quota = budget_left // len(remaining)
        for i in remaining:
            if quota > len(TRUNCATION_NOTICE):
                head_len = quota - len(TRUNCATION_NOTICE)
                kept[i] = notes[i][:head_len].rstrip() + TRUNCATION_NOTICE
            else:
                kept[i] = TRUNCATION_NOTICE.lstrip()[:quota]
    return [kept[i] for i in range(len(notes))]


async def prepare_multimodal_turn(
    db: aiosqlite.Connection,
    user_text: str,
    attachments: list[AttachmentSummary],
    *,
    force_two_stage: bool = False,
) -> PreparedMultimodalTurn:
    """Option C golden hybrid bridge: Fast Path for <=4 same-model images; batched two-stage otherwise."""
    effective_user = user_text.strip() or EMPTY_TEXT_INTENT_PROMPT
    if not attachments:
        return PreparedMultimodalTurn(augmented_user_text=user_text)

    ordered = sorted(
        attachments,
        key=lambda a: (a.batch_group_id or "", a.chunk_index or 0, a.id),
    )
    all_images = all(a.kind == "image" for a in ordered)
    same_model = await _is_same_vision_and_chat_model(db)

    # Case B: Fast Path only when vision == chat model, all images, and image count <= 4
    if not force_two_stage and same_model and all_images and len(ordered) <= MAX_FAST_PATH_IMAGES:
        att_refs = ", ".join(f"[附件 #{a.id}: {a.filename}]" for a in ordered)
        prompt_text = f"{effective_user}\n\n（隨附圖片：{att_refs}；若使用者要求保留或分類可呼叫 `pin_attachment`）"
        parts: list[dict[str, Any]] = [{"type": "text", "text": prompt_text}]
        for att in ordered:
            uri = encode_image_file_as_data_uri(resolve_attachment_disk_path(att.storage_path), att.mime_type)
            parts.append({"type": "image_url", "image_url": {"url": uri}})
        return PreparedMultimodalTurn(
            augmented_user_text=prompt_text,
            inline_content_parts=parts,
            vision_used=False,
            direct_fast_path=True,
        )

    # Case A: Two-Stage Vision + Chat (distinct models, PDFs, batched PDFs, or Fast Path fallback)
    notes: list[str] = []
    vision_used = False
    image_queue: list[tuple[AttachmentSummary, str]] = []

    for att in ordered:
        if att.kind == "pdf":
            try:
                pdf_note, used_v = await _process_pdf_attachment(db, att)
                notes.append(pdf_note)
                vision_used = vision_used or used_v
            except LLMConfigurationError as exc:
                notes.append(f"=== 文件 {att.filename} [附件 #{att.id}] ===\n[視覺辨識失敗：{exc.message}]")
        else:
            uri = encode_image_file_as_data_uri(resolve_attachment_disk_path(att.storage_path), att.mime_type)
            image_queue.append((att, uri))

    for start in range(0, len(image_queue), VISION_BATCH_SIZE):
        chunk = image_queue[start : start + VISION_BATCH_SIZE]
        batch_input = [(att.id, att.filename, uri) for att, uri in chunk]
        try:
            batch_res = await _call_vision_batch(db, batch_input)
            vision_used = True
            for att, _ in chunk:
                cat, extracted = batch_res.get(att.id, ("other", "（無法辨識圖片內容）"))
                await update_attachment_extraction(db, att.id, extracted_text=extracted, file_category=cat)
                notes.append(f"=== 圖片 {att.filename} [附件 #{att.id}] ===\n[分類: {cat}]\n{extracted}")
        except LLMConfigurationError as exc:
            for att, _ in chunk:
                notes.append(f"=== 圖片 {att.filename} [附件 #{att.id}] ===\n[視覺模型錯誤：{exc.message}]")

    budgeted_notes = apply_attachment_text_budget(notes)
    augmented = (
        f"{effective_user}\n\n"
        "## 本輪附件解析與視覺筆記（僅供參考與工具操作，附件 ID 可用於 pin_attachment）\n"
        + "\n\n".join(budgeted_notes)
    )
    return PreparedMultimodalTurn(
        augmented_user_text=augmented,
        inline_content_parts=None,
        vision_used=vision_used,
        direct_fast_path=False,
    )


async def fallback_to_two_stage(
    db: aiosqlite.Connection,
    user_text: str,
    attachments: list[AttachmentSummary],
) -> PreparedMultimodalTurn:
    """Gracefully downgrade a Fast Path turn to two-stage Vision + Chat after HTTP 400."""
    return await prepare_multimodal_turn(db, user_text, attachments, force_two_stage=True)
