"""Pure helper regexes, Vision-to-todo matching, and lock state helpers for tool_selector."""

from __future__ import annotations

import re
from typing import Any

from app.agent.tool_definitions import TOOL_NAME_TO_DOMAIN
from app.web_radar.firewall import extract_urls_from_text

IMPLICIT_COMPLETION_RE = re.compile(
    r"發給|寄給|寄出|傳給|交了|送出|做完|弄好|搞定|處理完|寫完|填完|買好|買好了|"
    r"剛發|剛寄|剛交|已經.*了|出來了|拿到了|領了|領回|取件|印好了|付完了|收到了|寄到了"
)
STICKER_LOCK_RE = re.compile(r"梗圖|貼圖|表情包|動圖|giphy|klipy|\bgif\b|鬥圖", re.IGNORECASE)
RECALL_BACKREF_RE = re.compile(
    r"上次|之前|以前|昨天|前幾天|記到哪|做到哪|讀到哪|還沒處理|沒對帳|有沒有說過|我記得"
)
GIF_CDN_URL_RE = re.compile(
    r"^https?://(?:(?:media\d*|c|static)\.)?"
    r"(?:tenor\.com|giphy\.com|klipy\.com|media\.discordapp\.net|cdn\.discordapp\.com)/",
    re.IGNORECASE,
)

_CJK_SPAN_RE = re.compile(r"[\u4e00-\u9fff]{2,}")
_EN_WORD_RE = re.compile(r"[a-z][a-z0-9_-]{2,}")

_CJK_STOP_BIGRAMS: frozenset[str] = frozenset({
    "我們", "你們", "他們", "這個", "那個", "一下", "一點", "今天", "明天", "昨天",
    "前天", "今年", "明年", "去年", "已經", "沒有", "可以", "需要", "處理", "完成",
    "事項", "待辦", "提醒", "照片", "圖片", "收據", "發票", "金額", "日期", "時間",
    "地點", "備註", "分類", "檔案", "內容", "總計", "小計", "合計", "現金", "刷卡",
    "付款", "找零", "單價", "數量", "品項", "明細", "消費", "商店", "營業", "統一",
    "編號", "有限", "股份", "公司", "中心", "台灣", "台北", "問題", "確認", "記得",
    "幫忙", "幫我", "東西", "事情", "準備", "安排", "目前", "剛才", "剛剛", "平裝",
})
_EN_STOP_WORDS: frozenset[str] = frozenset({
    "the", "and", "for", "with", "from", "this", "that", "have", "done", "todo",
    "item", "file", "image", "photo", "receipt", "invoice", "total", "date", "time",
    "http", "https", "www", "com", "jpg", "jpeg", "png", "webp", "pdf", "twd", "usd", "eur",
})


def has_non_gif_web_url(text: str) -> bool:
    """Return True if text contains at least one URL that is not a pure GIF picker / image CDN link."""
    urls = extract_urls_from_text(text)
    return any(not GIF_CDN_URL_RE.match(u.strip()) for u in urls)


def has_implicit_completion_cue(text: str) -> bool:
    """Return True when text contains everyday completion/pickup/payment phrases."""
    return bool(text and IMPLICIT_COMPLETION_RE.search(text))


def has_sticker_request_cue(text: str) -> bool:
    """Return True when text explicitly asks for a sticker, meme, or GIF."""
    return bool(text and STICKER_LOCK_RE.search(text))


def has_recall_backref_cue(text: str) -> bool:
    """Return True when text explicitly refers back to past discussions or unfinished history."""
    return bool(text and RECALL_BACKREF_RE.search(text))


def extract_last_turn_tool_domains(history: list[dict[str, Any]]) -> set[str]:
    """Scan the latest assistant/tool sequence before the current turn for sticky tool domains."""
    sticky: set[str] = set()
    for msg in reversed(history):
        role = str(msg.get("role") or "")
        if role == "user":
            break
        if role == "tool":
            tname = str(msg.get("name") or "")
            dom = TOOL_NAME_TO_DOMAIN.get(tname)
            if dom:
                sticky.add(dom)
        elif role == "assistant":
            for tc in msg.get("tool_calls") or []:
                if isinstance(tc, dict):
                    fn = tc.get("function")
                    tname = str(fn.get("name") or "") if isinstance(fn, dict) else ""
                    dom = TOOL_NAME_TO_DOMAIN.get(tname)
                    if dom:
                        sticky.add(dom)
    return sticky


def extract_meaningful_tokens(text: str) -> set[str]:
    """Extract non-stopword Chinese 2-grams and lowercase alphanumeric tokens (>=3 chars)."""
    lowered = (text or "").lower()
    if not lowered.strip():
        return set()
    tokens: set[str] = set()
    for span in _CJK_SPAN_RE.findall(lowered):
        for idx in range(len(span) - 1):
            bg = span[idx : idx + 2]
            if bg not in _CJK_STOP_BIGRAMS:
                tokens.add(bg)
    for word in _EN_WORD_RE.findall(lowered):
        if word not in _EN_STOP_WORDS:
            tokens.add(word)
    return tokens


def match_pending_todos_by_text(
    todo_titles: list[str],
    *,
    vision_texts: list[str],
    user_message: str = "",
) -> tuple[list[str], list[str]]:
    """Match pending todo titles against Vision excerpts and user text in pure memory (<1ms).

    Returns (vision_matched_titles, user_matched_titles) ordered by overlap score descending.
    """
    vision_tokens = extract_meaningful_tokens("\n".join(t for t in vision_texts if t and t.strip()))
    user_tokens = extract_meaningful_tokens(user_message)
    combined_tokens = vision_tokens | user_tokens

    vision_scored: list[tuple[int, int, str]] = []
    user_scored: list[tuple[int, int, str]] = []

    for idx, raw_title in enumerate(todo_titles):
        title = raw_title.strip()
        if not title:
            continue
        title_tokens = extract_meaningful_tokens(title)
        if not title_tokens:
            continue
        if vision_tokens:
            v_overlap = len(title_tokens & vision_tokens)
            c_overlap = len(title_tokens & combined_tokens)
            if v_overlap >= 1:
                vision_scored.append((c_overlap, -idx, title))
        if user_tokens:
            u_overlap = len(title_tokens & user_tokens)
            if u_overlap >= 1:
                user_scored.append((u_overlap, -idx, title))

    vision_scored.sort(reverse=True)
    user_scored.sort(reverse=True)
    return [t for _, _, t in vision_scored], [t for _, _, t in user_scored]


def clip_todo_hint(title: str, max_len: int = 24) -> str:
    """Truncate a todo title cleanly for compact Gate 1 active-state hints."""
    cleaned = title.strip()
    return cleaned if len(cleaned) <= max_len else cleaned[: max_len - 1] + "…"


__all__ = [
    "GIF_CDN_URL_RE",
    "IMPLICIT_COMPLETION_RE",
    "RECALL_BACKREF_RE",
    "STICKER_LOCK_RE",
    "clip_todo_hint",
    "extract_last_turn_tool_domains",
    "extract_meaningful_tokens",
    "has_implicit_completion_cue",
    "has_non_gif_web_url",
    "has_recall_backref_cue",
    "has_sticker_request_cue",
    "match_pending_todos_by_text",
]
