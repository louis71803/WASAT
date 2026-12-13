"""Agent conversation history loader, sliding window trimmer, and tool turn persistence."""

import json
from typing import Any

import aiosqlite

HISTORY_MESSAGE_WINDOW = 40
MAX_TOOL_RESULT_PERSIST_LENGTH = 2500


async def ensure_conversation(
    db: aiosqlite.Connection,
    conversation_id: int | None,
    first_message: str,
    channel: str = "web",
) -> int:
    """Find existing conversation or create a new thread with title from first message."""
    if conversation_id is not None:
        cursor = await db.execute(
            "SELECT id FROM conversations WHERE id = ?",
            (conversation_id,),
        )
        if await cursor.fetchone():
            return conversation_id

    title = first_message.strip()[:40] or "New Conversation"
    ins = await db.execute(
        """
        INSERT INTO conversations (title, channel, created_at, updated_at)
        VALUES (?, ?, datetime('now'), datetime('now'))
        """,
        (title, channel),
    )
    await db.commit()
    return ins.lastrowid or 1


async def load_history_messages(
    db: aiosqlite.Connection,
    conversation_id: int,
    limit: int = HISTORY_MESSAGE_WINDOW,
) -> list[dict[str, Any]]:
    """Load latest N messages in chronological order, restoring tool calls and pruning orphan tool outputs."""
    cursor = await db.execute(
        """
        SELECT role, content, tool_calls_json FROM messages
        WHERE conversation_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (conversation_id, limit),
    )
    rows = await cursor.fetchall()
    if not rows:
        return []

    raw_history: list[dict[str, Any]] = []
    for r in reversed(rows):
        role = str(r["role"])
        content = str(r["content"] or "")
        tc_json = r["tool_calls_json"]

        if role == "assistant" and tc_json:
            try:
                tc_payload = json.loads(tc_json)
                raw_history.append({"role": "assistant", "content": content, "tool_calls": tc_payload})
            except (json.JSONDecodeError, TypeError):
                raw_history.append({"role": "assistant", "content": content})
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
        elif role in ("user", "assistant"):
            raw_history.append({"role": role, "content": content})

    # Guard: Prune any orphan 'tool' messages at the start of sliding window
    while raw_history and raw_history[0].get("role") == "tool":
        raw_history.pop(0)

    return raw_history


async def persist_tool_call_message(
    db: aiosqlite.Connection,
    conversation_id: int,
    content: str,
    tool_calls_payload: list[dict[str, Any]],
) -> None:
    """Save the assistant message that initiated tool calls into SQLite messages."""
    await db.execute(
        """
        INSERT INTO messages (conversation_id, role, content, tool_calls_json)
        VALUES (?, 'assistant', ?, ?)
        """,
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
    if len(serialized) > MAX_TOOL_RESULT_PERSIST_LENGTH:
        truncated_text = serialized[:MAX_TOOL_RESULT_PERSIST_LENGTH] + '... [truncated]"}'
    else:
        truncated_text = serialized

    meta_json = json.dumps({"tool_call_id": tool_call_id, "name": tool_name}, ensure_ascii=False)
    await db.execute(
        """
        INSERT INTO messages (conversation_id, role, content, tool_calls_json)
        VALUES (?, 'tool', ?, ?)
        """,
        (conversation_id, truncated_text, meta_json),
    )
    await db.commit()


__all__ = [
    "HISTORY_MESSAGE_WINDOW",
    "MAX_TOOL_RESULT_PERSIST_LENGTH",
    "ensure_conversation",
    "load_history_messages",
    "persist_tool_call_message",
    "persist_tool_result_message",
]
