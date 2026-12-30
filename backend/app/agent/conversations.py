"""Conversation thread CRUD: listing, archiving, renaming, and L1-safe deletion."""

import json
from typing import Any

import aiosqlite

from app.agent.attachments import (
    delete_attachments_for_conversation,
    get_attachments_by_message_ids,
)
from app.agent.schemas import (
    ConversationDetailResponse,
    ConversationPatchRequest,
    ConversationSummary,
    MessageItem,
    ToolReceipt,
)
from app.agent.tool_receipts import build_tool_receipt
from app.core.events import MemoryDeleteRequestedEvent, event_bus
from app.stickers.selector import get_stickers_by_message_ids


async def list_conversations(
    db: aiosqlite.Connection,
    include_archived: bool = False,
) -> list[ConversationSummary]:
    """List conversations ordered by most recently updated, optionally including archived."""
    if include_archived:
        cursor = await db.execute(
            """
            SELECT c.*, p.name AS persona_name
            FROM conversations c
            LEFT JOIN personas p ON p.id = c.persona_id
            ORDER BY c.is_archived ASC, c.is_pinned DESC, c.updated_at DESC, c.id DESC
            """
        )
    else:
        cursor = await db.execute(
            """
            SELECT c.*, p.name AS persona_name
            FROM conversations c
            LEFT JOIN personas p ON p.id = c.persona_id
            WHERE c.is_archived = 0
            ORDER BY c.is_pinned DESC, c.updated_at DESC, c.id DESC
            """
        )
    rows = await cursor.fetchall()
    return [ConversationSummary(**dict(r)) for r in rows]


async def get_conversation_detail(
    db: aiosqlite.Connection,
    conversation_id: int,
) -> ConversationDetailResponse | None:
    """Fetch a conversation and its full message history."""
    cursor = await db.execute(
        """
        SELECT c.*, p.name AS persona_name
        FROM conversations c
        LEFT JOIN personas p ON p.id = c.persona_id
        WHERE c.id = ?
        """,
        (conversation_id,),
    )
    conv = await cursor.fetchone()
    if not conv:
        return None
    msg_cursor = await db.execute(
        """
        SELECT * FROM messages
        WHERE conversation_id = ?
        ORDER BY id ASC
        """,
        (conversation_id,),
    )
    raw_msgs = [dict(r) for r in await msg_cursor.fetchall()]
    all_msg_ids = [int(m["id"]) for m in raw_msgs]
    att_by_msg = await get_attachments_by_message_ids(db, all_msg_ids)
    sticker_by_msg = await get_stickers_by_message_ids(db, all_msg_ids)

    # Filter out internal tool records while reconstructing per-turn ToolReceipts (zero DB migration)
    filtered_msgs: list[MessageItem] = []
    call_args_map: dict[str, tuple[str, dict[str, Any]]] = {}
    pending_receipts: list[ToolReceipt] = []

    for m in raw_msgs:
        role = str(m.get("role", ""))
        content = str(m.get("content") or "").strip()
        tc_raw = m.get("tool_calls_json")

        if role == "user":
            pending_receipts.clear()
            call_args_map.clear()
            msg_id = int(m["id"])
            filtered_msgs.append(MessageItem(**m, attachments=att_by_msg.get(msg_id, [])))
            continue

        if role == "assistant" and tc_raw:
            try:
                tc_list = json.loads(str(tc_raw))
                if isinstance(tc_list, list):
                    for tc in tc_list:
                        if not isinstance(tc, dict):
                            continue
                        tc_id = str(tc.get("id") or "")
                        fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
                        t_name = str(fn.get("name") or "")
                        raw_args = fn.get("arguments")
                        parsed_args: dict[str, Any] = {}
                        if isinstance(raw_args, str) and raw_args.strip():
                            try:
                                loaded = json.loads(raw_args)
                                if isinstance(loaded, dict):
                                    parsed_args = loaded
                            except json.JSONDecodeError:
                                parsed_args = {}
                        elif isinstance(raw_args, dict):
                            parsed_args = raw_args
                        if tc_id and t_name:
                            call_args_map[tc_id] = (t_name, parsed_args)
            except (json.JSONDecodeError, TypeError):
                pass
            if not content:
                continue

        if role == "tool":
            t_name, t_args = "", {}
            if tc_raw:
                try:
                    meta = json.loads(str(tc_raw))
                    if isinstance(meta, dict):
                        tc_id = str(meta.get("tool_call_id") or "")
                        mapped_name, mapped_args = call_args_map.get(tc_id, ("", {}))
                        t_name = str(meta.get("name") or mapped_name or "")
                        t_args = mapped_args
                except (json.JSONDecodeError, TypeError):
                    pass
            if t_name:
                receipt = build_tool_receipt(t_name, t_args, str(m.get("content") or ""))
                if receipt is not None:
                    pending_receipts.append(receipt)
            continue

        msg_id = int(m["id"])
        attached_receipts = list(pending_receipts) if role == "assistant" else []
        if role == "assistant":
            pending_receipts.clear()
            call_args_map.clear()
        msg_sticker = sticker_by_msg.get(msg_id) if role == "assistant" else None
        filtered_msgs.append(
            MessageItem(
                **m,
                attachments=att_by_msg.get(msg_id, []),
                tool_receipts=attached_receipts,
                sticker=msg_sticker.model_dump() if msg_sticker is not None else None,
            )
        )

    return ConversationDetailResponse(**dict(conv), messages=filtered_msgs)


async def update_conversation(
    db: aiosqlite.Connection,
    conversation_id: int,
    patch: ConversationPatchRequest,
) -> ConversationSummary | None:
    """Update conversation title or archived status."""
    cur = await db.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,))
    existing = await cur.fetchone()
    if not existing:
        return None

    updates: list[str] = ["updated_at = datetime('now')"]
    params: list[object] = []

    if patch.title is not None:
        updates.append("title = ?")
        params.append(patch.title.strip())
    if patch.is_archived is not None:
        updates.append("is_archived = ?")
        params.append(1 if patch.is_archived else 0)
    if patch.is_pinned is not None:
        updates.append("is_pinned = ?")
        params.append(1 if patch.is_pinned else 0)

    params.append(conversation_id)
    await db.execute(
        f"UPDATE conversations SET {', '.join(updates)} WHERE id = ?",
        params,
    )
    await db.commit()

    refreshed = await db.execute(
        """
        SELECT c.*, p.name AS persona_name
        FROM conversations c
        LEFT JOIN personas p ON p.id = c.persona_id
        WHERE c.id = ?
        """,
        (conversation_id,),
    )
    row = await refreshed.fetchone()
    return ConversationSummary(**dict(row)) if row else None


async def delete_conversation(
    db: aiosqlite.Connection,
    conversation_id: int,
) -> bool:
    """Delete a conversation while preserving L1 user_profile_facts and cleaning FTS5."""
    cur = await db.execute("SELECT id FROM conversations WHERE id = ?", (conversation_id,))
    if not await cur.fetchone():
        return False

    # 1. Preserve L1 memory: detach source_message_id before deleting messages
    await db.execute(
        """
        UPDATE user_profile_facts
        SET source_message_id = NULL
        WHERE source_message_id IN (
            SELECT id FROM messages WHERE conversation_id = ?
        )
        """,
        (conversation_id,),
    )

    # 1.5. Clean physical attachment files & metadata linked to this conversation
    await delete_attachments_for_conversation(db, conversation_id)

    # 2. Explicitly delete messages so messages_ad FTS5 trigger fires cleanly
    await db.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))

    # 3. Clean stored vector embeddings for this conversation
    await db.execute(
        "DELETE FROM memory_embeddings WHERE source_type = 'message' AND conversation_id = ?",
        (conversation_id,),
    )

    # 4. Delete conversation record
    del_cur = await db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
    await db.commit()
    if del_cur.rowcount > 0:
        await event_bus.publish(
            MemoryDeleteRequestedEvent(source_type="message", conversation_id=conversation_id)
        )
        return True
    return False
