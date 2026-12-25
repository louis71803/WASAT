"""Agent conversation history loader, sliding window trimmer, and tool turn persistence."""

import json
from datetime import datetime
from typing import Any

import aiosqlite

from app.agent.bubbles import restore_bubble_separators_for_history
from app.agent.history_sanitize import sanitize_tool_call_sequence
from app.agent.persona import get_local_now, resolve_active_persona_id
from app.core.config import get_settings

HISTORY_MESSAGE_WINDOW = 40
MAX_TOOL_RESULT_PERSIST_LENGTH = 2500
KEEP_BUBBLE_FORMAT_RECENT_ASSISTANT = 3
ATTACHMENT_HISTORY_SNIPPET_CHARS = 160

_sanitize_tool_call_sequence = sanitize_tool_call_sequence


async def _load_attachment_tags_by_message(
    db: aiosqlite.Connection,
    user_msg_ids: list[int],
) -> dict[int, list[str]]:
    """Batch-load compact single-line attachment markers for recent user messages."""
    if not user_msg_ids:
        return {}
    ph = ", ".join("?" for _ in user_msg_ids)
    try:
        rows = await (
            await db.execute(
                f"""
                SELECT id, message_id, filename, file_category, extracted_text
                FROM message_attachments
                WHERE message_id IN ({ph})
                ORDER BY id ASC
                """,
                user_msg_ids,
            )
        ).fetchall()
    except aiosqlite.OperationalError:
        return {}
    grouped: dict[int, list[str]] = {}
    for r in rows:
        mid = int(r["message_id"])
        cat = str(r["file_category"] or "other")
        raw_txt = str(r["extracted_text"] or "").replace("\n", " ").strip()
        snip = f" | 摘錄: {raw_txt[:ATTACHMENT_HISTORY_SNIPPET_CHARS]}" if raw_txt else ""
        grouped.setdefault(mid, []).append(f"[隨附檔案 #{int(r['id'])}: {r['filename']} | 分類: {cat}{snip}]")
    return grouped


async def _is_bubble_split_enabled(db: aiosqlite.Connection) -> bool:
    """Return True if chat_bubble_split_enabled is on (default True)."""
    try:
        cur = await db.execute("SELECT value FROM app_settings WHERE key = 'chat_bubble_split_enabled'")
        row = await cur.fetchone()
        if row is not None:
            return str(row["value"]).strip().lower() not in ("0", "false", "no", "off")
    except aiosqlite.Error:
        pass
    return True


async def _resolve_user_timezone(db: aiosqlite.Connection) -> str:
    """Read user-configured IANA timezone from app_settings, falling back to env default."""
    try:
        cur = await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
        row = await cur.fetchone()
        if row and str(row["value"]).strip():
            return str(row["value"]).strip()
    except aiosqlite.Error:
        pass
    return get_settings().wasat_timezone


def _prepend_local_timestamp(content: str, created_at: str | None, tz_name: str) -> str:
    """Attach [MM/DD HH:MM] local timestamp prefix for LLM context only (never mutates DB)."""
    if not created_at or not content.strip():
        return content
    try:
        utc_dt = datetime.fromisoformat(str(created_at).strip())
        local_dt, _ = get_local_now(tz_name, now_utc=utc_dt)
        return f"{local_dt.strftime('[%m/%d %H:%M] ')}{content}"
    except ValueError:
        return content


async def ensure_conversation(
    db: aiosqlite.Connection,
    conversation_id: int | None,
    first_message: str,
    channel: str = "web",
    persona_id: int | None = None,
) -> int:
    """Find existing conversation or create a new thread tagged with the target persona_id."""
    if conversation_id is not None:
        cursor = await db.execute("SELECT id FROM conversations WHERE id = ?", (conversation_id,))
        if await cursor.fetchone():
            return conversation_id

    target_pid = persona_id if persona_id is not None else await resolve_active_persona_id(db)
    title = first_message.strip()[:40] or "New Conversation"
    ins = await db.execute(
        """
        INSERT INTO conversations (title, channel, persona_id, created_at, updated_at)
        VALUES (?, ?, ?, datetime('now'), datetime('now'))
        """,
        (title, channel, target_pid),
    )
    await db.commit()
    return ins.lastrowid or 1


async def load_history_messages(
    db: aiosqlite.Connection,
    conversation_id: int,
    limit: int = HISTORY_MESSAGE_WINDOW,
) -> list[dict[str, Any]]:
    """Load latest N messages in chronological order, injecting local timestamps for LLM context."""
    cursor = await db.execute(
        """
        SELECT id, role, content, tool_calls_json, created_at FROM messages
        WHERE conversation_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (conversation_id, limit),
    )
    rows = await cursor.fetchall()
    if not rows:
        return []

    tz_name = await _resolve_user_timezone(db)
    bubble_split_on = await _is_bubble_split_enabled(db)
    chronological = [dict(r) for r in reversed(rows)]
    user_msg_ids = [int(item["id"]) for item in chronological if str(item["role"]) == "user" and item.get("id") is not None]
    att_tags_by_msg = await _load_attachment_tags_by_message(db, user_msg_ids)
    preserve_bubble_indices: set[int] = set()
    if bubble_split_on:
        asst_indices = [
            idx
            for idx, item in enumerate(chronological)
            if str(item["role"]) == "assistant" and not item["tool_calls_json"]
        ]
        preserve_bubble_indices = set(asst_indices[-KEEP_BUBBLE_FORMAT_RECENT_ASSISTANT:])

    raw_history: list[dict[str, Any]] = []
    for idx, row_dict in enumerate(chronological):
        role = str(row_dict["role"])
        content = str(row_dict["content"] or "")
        tc_json = row_dict["tool_calls_json"]
        created_at = row_dict.get("created_at")

        if role == "assistant" and tc_json:
            cleaned_asst = restore_bubble_separators_for_history(content)
            try:
                tc_payload = json.loads(tc_json)
                raw_history.append({"role": "assistant", "content": cleaned_asst, "tool_calls": tc_payload})
            except (json.JSONDecodeError, TypeError):
                raw_history.append({"role": "assistant", "content": cleaned_asst})
        elif role == "tool":
            tool_call_id, tool_name = "call_fallback", "tool"
            if tc_json:
                try:
                    meta = json.loads(tc_json)
                    if isinstance(meta, dict):
                        tool_call_id = meta.get("tool_call_id", tool_call_id)
                        tool_name = meta.get("name", tool_name)
                except (json.JSONDecodeError, TypeError):
                    pass
            raw_history.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": tool_name,
                "content": content,
            })
        elif role == "user":
            mid = int(row_dict["id"]) if row_dict.get("id") is not None else None
            tags = att_tags_by_msg.get(mid, []) if mid is not None else []
            combined_user = (f"{content}\n" + "\n".join(tags)).strip() if tags else content
            raw_history.append({
                "role": "user",
                "content": _prepend_local_timestamp(combined_user, created_at, tz_name),
            })
        elif role == "assistant":
            asst_content = (
                content if idx in preserve_bubble_indices else restore_bubble_separators_for_history(content)
            )
            raw_history.append({"role": "assistant", "content": asst_content})

    return sanitize_tool_call_sequence(raw_history)


async def persist_tool_call_message(
    db: aiosqlite.Connection,
    conversation_id: int,
    content: str,
    tool_calls_payload: list[dict[str, Any]],
) -> None:
    """Save the assistant message that initiated tool calls into SQLite messages."""
    await db.execute(
        "INSERT INTO messages (conversation_id, role, content, tool_calls_json) VALUES (?, 'assistant', ?, ?)",
        (conversation_id, content, json.dumps(tool_calls_payload, ensure_ascii=False)),
    )
    await db.commit()


async def persist_tool_result_message(
    db: aiosqlite.Connection,
    conversation_id: int,
    tool_call_id: str,
    tool_name: str,
    result_data: Any,
) -> None:
    """Save the tool execution outcome into SQLite messages, truncating large bodies <= 2500 chars."""
    serialized = json.dumps(result_data, ensure_ascii=False)
    truncated_text = (
        serialized[:MAX_TOOL_RESULT_PERSIST_LENGTH] + '... [truncated]"}'
        if len(serialized) > MAX_TOOL_RESULT_PERSIST_LENGTH
        else serialized
    )
    meta_json = json.dumps({"tool_call_id": tool_call_id, "name": tool_name}, ensure_ascii=False)
    await db.execute(
        "INSERT INTO messages (conversation_id, role, content, tool_calls_json) VALUES (?, 'tool', ?, ?)",
        (conversation_id, truncated_text, meta_json),
    )
    await db.commit()


__all__ = [
    "HISTORY_MESSAGE_WINDOW",
    "MAX_TOOL_RESULT_PERSIST_LENGTH",
    "_sanitize_tool_call_sequence",
    "ensure_conversation",
    "load_history_messages",
    "persist_tool_call_message",
    "persist_tool_result_message",
    "sanitize_tool_call_sequence",
]
