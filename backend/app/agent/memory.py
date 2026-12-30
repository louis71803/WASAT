"""L1 user profile facts (action-verified, history-preserving, status/expiry aware) and memory search."""

from datetime import UTC, datetime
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


def _is_not_expired(expires_at: str | None, now_utc: datetime) -> bool:
    """Return True when expires_at is empty or still in the future."""
    raw = (expires_at or "").strip()
    if not raw:
        return True
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt > now_utc
    except ValueError:
        return True


def _row_to_fact(row: aiosqlite.Row) -> ProfileFactResponse:
    d = dict(row)
    return ProfileFactResponse(
        id=int(d["id"]),
        category=str(d["category"]),
        fact_key=str(d["fact_key"]),
        fact_value=str(d["fact_value"]),
        previous_value=d.get("previous_value"),
        source_message_id=d.get("source_message_id"),
        fact_type=str(d.get("fact_type") or "fact"),
        source=str(d.get("source") or "user_explicit"),
        confidence=float(d["confidence"]) if d.get("confidence") is not None else 1.0,
        status=str(d.get("status") or "active"),
        evidence_quote=d.get("evidence_quote"),
        expires_at=d.get("expires_at"),
        updated_at=str(d["updated_at"]),
    )


async def upsert_profile_fact(
    db: aiosqlite.Connection,
    payload: ProfileFactUpsertRequest,
) -> ProfileFactResponse:
    """Insert or update an explicit L1 user profile fact (forced user_explicit, confidence=1.0)."""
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
            SET fact_value = ?, previous_value = ?, source_message_id = ?,
                source = 'user_explicit', confidence = 1.0, status = 'active',
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (fact_value, prev_val, payload.source_message_id, existing["id"]),
        )
        fact_id = int(existing["id"])
    else:
        ins_cursor = await db.execute(
            """
            INSERT INTO user_profile_facts (
                category, fact_key, fact_value, previous_value, source_message_id,
                fact_type, source, confidence, status, updated_at
            )
            VALUES (?, ?, ?, NULL, ?, 'fact', 'user_explicit', 1.0, 'active', datetime('now'))
            """,
            (category, fact_key, fact_value, payload.source_message_id),
        )
        fact_id = ins_cursor.lastrowid or 1

    await db.commit()
    row_cursor = await db.execute("SELECT * FROM user_profile_facts WHERE id = ?", (fact_id,))
    row = await row_cursor.fetchone()
    assert row is not None
    return _row_to_fact(row)


async def list_profile_facts(
    db: aiosqlite.Connection,
    *,
    now_utc: datetime | None = None,
) -> list[ProfileFactResponse]:
    """Return active, non-expired L1 user profile facts ordered by category and key."""
    ref_now = now_utc or datetime.now(UTC)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=UTC)
    cursor = await db.execute(
        """
        SELECT * FROM user_profile_facts
        WHERE status = 'active'
        ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END,
                 updated_at DESC,
                 id DESC
        """
    )
    rows = await cursor.fetchall()
    return [_row_to_fact(r) for r in rows if _is_not_expired(dict(r).get("expires_at"), ref_now)]


async def update_profile_fact(
    db: aiosqlite.Connection,
    fact_id: int,
    fact_value: str,
    category: str | None = None,
) -> ProfileFactResponse | None:
    """Update an existing L1 profile fact manually (forced user_explicit, confidence=1.0)."""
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
        SET fact_value = ?, previous_value = ?, category = ?,
            source = 'user_explicit', confidence = 1.0, status = 'active',
            updated_at = datetime('now')
        WHERE id = ?
        """,
        (clean_val, prev_val, new_cat, fact_id),
    )
    await db.commit()

    cur = await db.execute("SELECT * FROM user_profile_facts WHERE id = ?", (fact_id,))
    row = await cur.fetchone()
    return _row_to_fact(row) if row else None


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


_L1_CATEGORY_LABELS: dict[str, str] = {
    "personal": "個人背景", "finance": "財務與記帳習慣", "schedule": "排程與作息",
    "preference": "日常偏好", "proactive": "提醒與靜默規則", "health": "健康與運動",
}
_L1_CATEGORY_ORDER = ("personal", "finance", "schedule", "preference", "proactive", "health", "other")


async def format_l1_profile_markdown(db: aiosqlite.Connection) -> str:
    """Format active, non-expired L1 facts grouped by Chinese life topic while keeping exact keys."""
    facts = (await list_profile_facts(db))[:30]
    if not facts:
        return ""

    grouped: dict[str, list[ProfileFactResponse]] = {}
    for fact in facts:
        cat = fact.category.strip().lower()
        grouped.setdefault(cat if cat in _L1_CATEGORY_LABELS else "other", []).append(fact)

    ordered = sorted(
        grouped.keys(),
        key=lambda k: (
            0 if any(f.source == "user_explicit" for f in grouped[k]) else 1,
            _L1_CATEGORY_ORDER.index(k) if k in _L1_CATEGORY_ORDER else len(_L1_CATEGORY_ORDER),
        ),
    )
    sections = [
        "\n".join(
            [f"### {_L1_CATEGORY_LABELS.get(b, '其他備忘')}"]
            + [f"- {f.fact_value}（鍵：`{f.fact_key}`）" for f in grouped[b]]
        )
        for b in ordered
    ]
    return "\n\n".join(sections)


async def search_conversation_memory(
    db: aiosqlite.Connection,
    query: str,
    limit: int = 10,
) -> list[MemorySearchHit]:
    """Search chats and diaries using hybrid RRF (FTS5/LIKE + optional semantic vector)."""
    from app.agent.hybrid_search import hybrid_search_memories

    return await hybrid_search_memories(db, query=query, limit=limit)
