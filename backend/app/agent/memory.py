"""L1 user profile facts (action-verified, history-preserving) and FTS5/LIKE memory search."""

from typing import Protocol

import aiosqlite

from app.agent.schemas import (
    MemorySearchHit,
    ProfileFactResponse,
    ProfileFactUpsertRequest,
)


class VectorRetriever(Protocol):
    """Phase 2A extension protocol for optional sqlite-vec semantic memory retrieval."""

    async def search_similar(self, query: str, top_k: int = 5) -> list[MemorySearchHit]:
        """Return semantically similar conversation messages."""
        ...


async def upsert_profile_fact(
    db: aiosqlite.Connection,
    payload: ProfileFactUpsertRequest,
) -> ProfileFactResponse:
    """Insert or update an L1 user profile fact while preserving previous_value history."""
    category = payload.category.strip() or "preference"
    fact_key = payload.fact_key.strip()
    fact_value = payload.fact_value.strip()

    cursor = await db.execute(
        "SELECT id, fact_value, previous_value FROM user_profile_facts WHERE category = ? AND fact_key = ?",
        (category, fact_key),
    )
    existing = await cursor.fetchone()

    if existing:
        old_val = str(existing["fact_value"])
        prev_val = old_val if old_val != fact_value else existing["previous_value"]
        await db.execute(
            """
            UPDATE user_profile_facts
            SET fact_value = ?, previous_value = ?, source_message_id = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (fact_value, prev_val, payload.source_message_id, existing["id"]),
        )
        fact_id = int(existing["id"])
    else:
        ins_cursor = await db.execute(
            """
            INSERT INTO user_profile_facts (
                category, fact_key, fact_value, previous_value, source_message_id, updated_at
            )
            VALUES (?, ?, ?, NULL, ?, datetime('now'))
            """,
            (category, fact_key, fact_value, payload.source_message_id),
        )
        fact_id = ins_cursor.lastrowid or 1

    await db.commit()
    row_cursor = await db.execute("SELECT * FROM user_profile_facts WHERE id = ?", (fact_id,))
    row = await row_cursor.fetchone()
    assert row is not None
    return ProfileFactResponse(**dict(row))


async def list_profile_facts(db: aiosqlite.Connection) -> list[ProfileFactResponse]:
    """Return all L1 user profile facts ordered by category and key."""
    cursor = await db.execute(
        "SELECT * FROM user_profile_facts ORDER BY category ASC, fact_key ASC"
    )
    rows = await cursor.fetchall()
    return [ProfileFactResponse(**dict(r)) for r in rows]


async def update_profile_fact(
    db: aiosqlite.Connection,
    fact_id: int,
    fact_value: str,
    category: str | None = None,
) -> ProfileFactResponse | None:
    """Update an existing L1 profile fact value, recording previous_value."""
    cursor = await db.execute(
        "SELECT id, category, fact_key, fact_value, previous_value, source_message_id FROM user_profile_facts WHERE id = ?",
        (fact_id,),
    )
    existing = await cursor.fetchone()
    if not existing:
        return None

    clean_val = fact_value.strip()
    old_val = str(existing["fact_value"])
    prev_val = old_val if old_val != clean_val else existing["previous_value"]
    new_cat = category.strip() if category and category.strip() else existing["category"]

    await db.execute(
        """
        UPDATE user_profile_facts
        SET fact_value = ?, previous_value = ?, category = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (clean_val, prev_val, new_cat, fact_id),
    )
    await db.commit()

    cur = await db.execute("SELECT * FROM user_profile_facts WHERE id = ?", (fact_id,))
    row = await cur.fetchone()
    return ProfileFactResponse(**dict(row)) if row else None


async def delete_profile_fact(db: aiosqlite.Connection, fact_id: int) -> bool:
    """Delete an L1 profile fact by ID."""
    cur = await db.execute("DELETE FROM user_profile_facts WHERE id = ?", (fact_id,))
    await db.commit()
    return cur.rowcount > 0


async def delete_profile_fact_by_key(db: aiosqlite.Connection, fact_key: str) -> bool:
    """Delete an L1 profile fact by exact fact_key."""
    cur = await db.execute("DELETE FROM user_profile_facts WHERE fact_key = ?", (fact_key.strip(),))
    await db.commit()
    return cur.rowcount > 0


async def format_l1_profile_markdown(db: aiosqlite.Connection) -> str:
    """Format L1 user profile facts as a compact pointer block for System Prompt."""
    facts = await list_profile_facts(db)
    if not facts:
        return ""
    lines = [f"- [{f.category}] {f.fact_key}: {f.fact_value}" for f in facts[:30]]
    return "\n".join(lines)


async def search_conversation_memory(
    db: aiosqlite.Connection,
    query: str,
    limit: int = 10,
) -> list[MemorySearchHit]:
    """Search messages via FTS5 trigram (>=3 chars) or LIKE fallback (<3 chars e.g. '拉麵')."""
    cleaned = query.strip()
    if not cleaned:
        return []

    safe_limit = max(1, min(50, limit))
    if len(cleaned) < 3:
        # SQLite FTS5 trigram requires >= 3 chars; fallback to LIKE for 1-2 char CJK queries
        cursor = await db.execute(
            """
            SELECT id AS message_id, conversation_id, role, content, created_at
            FROM messages
            WHERE content LIKE ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (f"%{cleaned}%", safe_limit),
        )
        rows = await cursor.fetchall()
        return [MemorySearchHit(**dict(r)) for r in rows]

    escaped = cleaned.replace('"', '""')
    cursor = await db.execute(
        """
        SELECT m.id AS message_id, m.conversation_id, m.role, m.content, m.created_at
        FROM messages_fts f
        JOIN messages m ON m.id = f.rowid
        WHERE messages_fts MATCH ?
        ORDER BY m.id DESC
        LIMIT ?
        """,
        (f'"{escaped}"', safe_limit),
    )
    rows = await cursor.fetchall()
    if rows:
        return [MemorySearchHit(**dict(r)) for r in rows]

    # Secondary fallback if exact phrase in trigram didn't match
    like_cursor = await db.execute(
        """
        SELECT id AS message_id, conversation_id, role, content, created_at
        FROM messages
        WHERE content LIKE ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (f"%{cleaned}%", safe_limit),
    )
    return [MemorySearchHit(**dict(r)) for r in await like_cursor.fetchall()]
