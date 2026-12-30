"""Shared reply-quote sanitization, formatting, and Web reply-context resolution."""

import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

import aiosqlite

from app.agent.persona import get_local_now
from app.core.config import get_settings

_NESTED_QUOTE_RE = re.compile(r"^\s*\[引用回覆[^\n]*?」\]\s*")
_NESTED_FALLBACK_RE = re.compile(r"^\s*\[引用回覆[^\n\]]*\]\s*")
_WHITESPACE_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://[^\s<>「」\]\)\"']+")
_GIF_IMAGE_HOSTS = ("giphy.com", "tenor.com", "klipy.com")
_GIF_IMAGE_EXTS = (".gif", ".webp", ".png", ".apng")
_LONG_URL_THRESHOLD = 48
_NOTIF_LOOKBACK_HOURS = 6
_NOTIF_TIME_MATCH_SEC = 120


def _is_gif_or_image_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    host = (parsed.hostname or "").lower()
    if any(host == dom or host.endswith(f".{dom}") for dom in _GIF_IMAGE_HOSTS):
        return True
    return (parsed.path or "").lower().endswith(_GIF_IMAGE_EXTS)


def _prettify_quote_urls(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return ""
    if _URL_RE.fullmatch(stripped) and _is_gif_or_image_url(stripped):
        return "[GIF 動圖]"

    def _shorten(match: re.Match[str]) -> str:
        url = match.group(0)
        if len(url) <= _LONG_URL_THRESHOLD:
            return url
        try:
            parsed = urlparse(url)
            if parsed.netloc:
                return f"{parsed.scheme}://{parsed.netloc}/…"
        except ValueError:
            pass
        return url

    return _URL_RE.sub(_shorten, stripped)


def sanitize_reply_snippet(text: str, max_len: int = 160) -> str:
    """Strip nested reply prefixes, prettify GIF/long URLs, flatten separators, keep emojis, and truncate."""
    if not text or max_len <= 0:
        return ""
    cleaned = text
    while True:
        updated = _NESTED_QUOTE_RE.sub("", cleaned)
        updated = _NESTED_FALLBACK_RE.sub("", updated) if updated == cleaned else updated
        if updated == cleaned:
            break
        cleaned = updated
    cleaned = _WHITESPACE_RE.sub(" ", cleaned.replace("|||", " ")).strip()
    cleaned = _prettify_quote_urls(cleaned)
    if not cleaned or len(cleaned) <= max_len:
        return cleaned
    return "…" if max_len == 1 else f"{cleaned[: max_len - 1].rstrip()}…"


def format_reply_prefix(
    *, speaker: str, snippet: str, time_str: str = "", notification_id: int | None = None
) -> str:
    """Format unified Web/Discord reply quote header line."""
    clean_snippet = sanitize_reply_snippet(snippet)
    if not clean_snippet:
        return ""
    header = f"{(speaker or '夥伴').strip() or '夥伴'} {time_str.strip()}".strip()
    notif = f" | 通知 #{notification_id}" if notification_id is not None else ""
    return f"[引用回覆 {header}{notif}：「{clean_snippet}」]"


def prepend_reply_prefix(user_text: str, prefix: str | None) -> str:
    """Prepend a non-empty reply quote prefix above user_text."""
    clean = (prefix or "").strip()
    return (f"{clean}\n{user_text}" if user_text else clean) if clean else user_text


def _parse_utc_dt(raw: str | None) -> datetime | None:
    if not raw or not str(raw).strip():
        return None
    try:
        dt = datetime.fromisoformat(str(raw).strip())
    except ValueError:
        return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)

async def resolve_user_timezone(db: aiosqlite.Connection) -> str:
    """Read configured IANA timezone from app_settings or fall back to env default."""
    try:
        row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
        if row and str(row["value"]).strip():
            return str(row["value"]).strip()
    except aiosqlite.Error:
        pass
    return get_settings().wasat_timezone


async def _lookup_attachment_fallback(db: aiosqlite.Connection, message_id: int) -> str:
    """Return [附件：filename] fallback for pure-attachment messages without text."""
    names: list[str] = []
    for sql in (
        "SELECT filename FROM message_attachments WHERE message_id = ? ORDER BY id ASC",
        "SELECT a.filename FROM message_attachment_refs r JOIN message_attachments a ON a.id = r.attachment_id WHERE r.message_id = ? ORDER BY r.id ASC",
    ):
        try:
            for r in await (await db.execute(sql, (message_id,))).fetchall():
                fname = str(r["filename"] or "").strip()
                if fname and fname not in names:
                    names.append(fname)
        except aiosqlite.Error:
            continue
    return (f"[附件：{names[0]}]" if len(names) == 1 else f"[附件：{names[0]} 等 {len(names)} 個檔案]") if names else ""


async def _find_matching_notification_id(
    db: aiosqlite.Connection, msg_dt: datetime | None, msg_content: str, snippet: str
) -> int | None:
    """Find most recent pending notification (within 6h) matching an assistant message."""
    try:
        rows = await (await db.execute(
            "SELECT id, title, message, created_at FROM notifications WHERE status = 'pending' ORDER BY id DESC LIMIT 30"
        )).fetchall()
    except aiosqlite.Error:
        return None
    cutoff = datetime.now(UTC) - timedelta(hours=_NOTIF_LOOKBACK_HOURS)
    clean_content, short_snip = sanitize_reply_snippet(msg_content, max_len=400), (snippet[:40] if len(snippet) >= 4 else "")
    for r in rows:
        n_dt = _parse_utc_dt(r["created_at"])
        if n_dt is not None and n_dt < cutoff:
            continue
        if msg_dt and n_dt and abs((msg_dt - n_dt).total_seconds()) <= _NOTIF_TIME_MATCH_SEC:
            return int(r["id"])
        n_msg, n_title = sanitize_reply_snippet(str(r["message"] or ""), max_len=200), str(r["title"] or "").strip()
        if (short_snip and (short_snip in n_msg or (n_title and short_snip in n_title))) or (
            len(n_msg) >= 4 and (n_msg in clean_content or n_msg in snippet)
        ):
            return int(r["id"])
    return None


async def resolve_web_reply_prefix(
    db: aiosqlite.Connection, conversation_id: int | None,
    reply_to_message_id: int | None, reply_to_snippet: str | None = None,
) -> str | None:
    """Resolve a Web reply target into a unified [引用回覆 ...] prefix string."""
    clean_override = sanitize_reply_snippet(reply_to_snippet or "")
    if reply_to_message_id is None:
        return format_reply_prefix(speaker="夥伴", snippet=clean_override) if clean_override else None
    where = "WHERE m.id = ? AND m.conversation_id = ?" if conversation_id is not None else "WHERE m.id = ?"
    params: tuple[int, ...] = (reply_to_message_id, conversation_id) if conversation_id is not None else (reply_to_message_id,)
    row = await (await db.execute(
        f"SELECT m.id, m.role, m.content, m.created_at, p.name AS persona_name FROM messages m "
        f"JOIN conversations c ON c.id = m.conversation_id LEFT JOIN personas p ON p.id = c.persona_id {where}",
        params,
    )).fetchone()
    if row is None:
        return None
    role, raw_content = str(row["role"] or ""), str(row["content"] or "")
    speaker = "你的先前訊息" if role == "user" else (str(row["persona_name"] or "").strip() or "夥伴")
    snippet = clean_override or sanitize_reply_snippet(raw_content) or await _lookup_attachment_fallback(db, int(row["id"])) or "[訊息內容]"
    msg_dt = _parse_utc_dt(row["created_at"])
    time_str = get_local_now(await resolve_user_timezone(db), now_utc=msg_dt)[0].strftime("%H:%M") if msg_dt else ""
    notif_id = await _find_matching_notification_id(db, msg_dt, raw_content, snippet) if role == "assistant" else None
    return format_reply_prefix(speaker=speaker, snippet=snippet, time_str=time_str, notification_id=notif_id)
