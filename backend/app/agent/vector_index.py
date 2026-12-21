"""Vector memory indexing, batch reindex/clear, and non-blocking EventBus workers."""

import asyncio
from contextlib import suppress
from datetime import UTC, datetime

import aiosqlite

from app.agent.semantic_config import (
    get_semantic_runtime_config,
    resolve_embedding_endpoint,
    upsert_semantic_setting,
)
from app.agent.semantic_schemas import SemanticReindexResponse
from app.agent.tombstones import (
    is_blocked_by_tombstones,
    is_text_blocked_by_hashes,
    load_tombstone_hashes,
)
from app.core.database import get_db_connection
from app.core.events import (
    MemoryDeleteRequestedEvent,
    MemoryIndexRequestedEvent,
    event_bus,
)
from app.llm.embedding_client import EmbeddingClientError, embed_texts, pack_vector

MIN_MESSAGE_INDEX_LEN = 8
REINDEX_BATCH_SIZE = 16
PREVIEW_MAX_LEN = 280

_background_tasks: set[asyncio.Task[None]] = set()


def _now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")


async def record_semantic_error(db: aiosqlite.Connection, message: str) -> None:
    """Persist latest semantic memory error without raising."""
    with suppress(aiosqlite.Error):
        await upsert_semantic_setting(db, "semantic_last_error", message[:300])
        await db.commit()


async def _record_indexed_ok(db: aiosqlite.Connection) -> None:
    with suppress(aiosqlite.Error):
        await upsert_semantic_setting(db, "semantic_last_indexed_at", _now_iso())
        await upsert_semantic_setting(db, "semantic_last_error", "")
        await db.commit()


async def _load_source_item(
    db: aiosqlite.Connection,
    source_type: str,
    source_id: int,
) -> tuple[str, int | None, str] | None:
    """Load eligible source text, conversation_id, and created_at; skip short/tool/empty items."""
    if source_type == "message":
        row = await (
            await db.execute(
                "SELECT role, content, conversation_id, created_at FROM messages WHERE id = ?",
                (source_id,),
            )
        ).fetchone()
        if not row or str(row["role"]) not in ("user", "assistant"):
            return None
        cleaned = str(row["content"] or "").strip()
        if len(cleaned) < MIN_MESSAGE_INDEX_LEN:
            return None
        return cleaned, int(row["conversation_id"]), str(row["created_at"] or _now_iso())

    if source_type == "diary":
        row = await (
            await db.execute(
                "SELECT title, content, entry_date, created_at FROM diary_entries WHERE id = ?",
                (source_id,),
            )
        ).fetchone()
        if not row:
            return None
        combined = f"{str(row['title'] or '').strip()}\n{str(row['content'] or '').strip()}".strip()
        if not combined:
            return None
        return combined, None, str(row["created_at"] or row["entry_date"] or _now_iso())

    return None


async def _upsert_embedding(
    db: aiosqlite.Connection,
    source_type: str,
    source_id: int,
    conversation_id: int | None,
    text: str,
    model_name: str,
    vec: list[float],
    created_at: str,
) -> None:
    await db.execute(
        """
        INSERT INTO memory_embeddings (
            source_type, source_id, conversation_id, content_preview,
            model_name, dimensions, embedding_blob, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_type, source_id) DO UPDATE SET
            conversation_id = excluded.conversation_id,
            content_preview = excluded.content_preview,
            model_name = excluded.model_name,
            dimensions = excluded.dimensions,
            embedding_blob = excluded.embedding_blob,
            created_at = excluded.created_at
        """,
        (source_type, source_id, conversation_id, text[:PREVIEW_MAX_LEN], model_name, len(vec), pack_vector(vec), created_at),
    )


async def index_single_memory(db: aiosqlite.Connection, source_type: str, source_id: int) -> bool:
    """Embed and upsert one eligible message or diary entry when semantic memory is enabled."""
    cfg = await get_semantic_runtime_config(db)
    if not cfg.enabled:
        return False
    item = await _load_source_item(db, source_type, source_id)
    if item is None:
        return False
    base_url, api_key, model = await resolve_embedding_endpoint(db)
    if not base_url or not model:
        return False

    text, conv_id, created_at = item
    if await is_blocked_by_tombstones(db, [text]):
        return False
    try:
        vectors = await embed_texts(base_url, api_key, model, [text], timeout=15.0)
    except EmbeddingClientError as exc:
        await record_semantic_error(db, exc.message)
        return False

    await _upsert_embedding(db, source_type, source_id, conv_id, text, model, vectors[0], created_at)
    await _record_indexed_ok(db)
    return True


async def reindex_all_memories(db: aiosqlite.Connection, full_rebuild: bool = False) -> SemanticReindexResponse:
    """Batch-index missing/mismatched messages & diaries, or wipe and rebuild all vectors."""
    base_url, api_key, model = await resolve_embedding_endpoint(db)
    if not base_url or not model:
        return SemanticReindexResponse(indexed_messages=0, indexed_diaries=0, skipped=0, errors=["Embedding endpoint or model is not configured."])

    if full_rebuild:
        await db.execute("DELETE FROM memory_embeddings")
        await db.commit()

    existing: dict[tuple[str, int], str] = {}
    if not full_rebuild:
        rows = await (await db.execute("SELECT source_type, source_id, model_name FROM memory_embeddings")).fetchall()
        existing = {(str(r["source_type"]), int(r["source_id"])): str(r["model_name"]) for r in rows}

    candidates: list[tuple[str, int, int | None, str, str]] = []
    skipped = 0
    tombstones = await load_tombstone_hashes(db)

    for r in await (await db.execute("SELECT id, conversation_id, role, content, created_at FROM messages ORDER BY id ASC")).fetchall():
        cleaned = str(r["content"] or "").strip()
        key = ("message", int(r["id"]))
        if (
            str(r["role"]) not in ("user", "assistant")
            or len(cleaned) < MIN_MESSAGE_INDEX_LEN
            or (not full_rebuild and existing.get(key) == model)
            or is_text_blocked_by_hashes([cleaned], tombstones)
        ):
            skipped += 1
        else:
            candidates.append(("message", int(r["id"]), int(r["conversation_id"]), cleaned, str(r["created_at"] or _now_iso())))

    for r in await (await db.execute("SELECT id, title, content, entry_date, created_at FROM diary_entries ORDER BY id ASC")).fetchall():
        combined = f"{str(r['title'] or '').strip()}\n{str(r['content'] or '').strip()}".strip()
        key = ("diary", int(r["id"]))
        if (
            not combined
            or (not full_rebuild and existing.get(key) == model)
            or is_text_blocked_by_hashes([combined], tombstones)
        ):
            skipped += 1
        else:
            candidates.append(("diary", int(r["id"]), None, combined, str(r["created_at"] or r["entry_date"] or _now_iso())))

    indexed_messages = 0
    indexed_diaries = 0
    errors: list[str] = []

    for offset in range(0, len(candidates), REINDEX_BATCH_SIZE):
        batch = candidates[offset : offset + REINDEX_BATCH_SIZE]
        try:
            vectors = await embed_texts(base_url, api_key, model, [c[3] for c in batch], timeout=30.0)
        except EmbeddingClientError as exc:
            errors.append(exc.message)
            await record_semantic_error(db, exc.message)
            break
        for (src_type, src_id, conv_id, text, created_at), vec in zip(batch, vectors, strict=True):
            await _upsert_embedding(db, src_type, src_id, conv_id, text, model, vec, created_at)
            if src_type == "message":
                indexed_messages += 1
            else:
                indexed_diaries += 1
        await db.commit()

    if not errors and (indexed_messages > 0 or indexed_diaries > 0):
        await _record_indexed_ok(db)
    elif not errors:
        await upsert_semantic_setting(db, "semantic_last_error", "")
        await db.commit()

    return SemanticReindexResponse(
        indexed_messages=indexed_messages,
        indexed_diaries=indexed_diaries,
        skipped=skipped,
        errors=errors,
    )


async def clear_all_embeddings(db: aiosqlite.Connection) -> int:
    """Clear all rows from memory_embeddings and return deleted row count."""
    cur = await db.execute("DELETE FROM memory_embeddings")
    await db.commit()
    return cur.rowcount or 0


async def _bg_index_worker(event: MemoryIndexRequestedEvent) -> None:
    """Run vector indexing inside an isolated short SQLite connection."""
    with suppress(EmbeddingClientError, aiosqlite.Error, OSError, ValueError):
        async with get_db_connection() as db:
            await index_single_memory(db, event.source_type, event.source_id)


async def _on_memory_index_requested(event: MemoryIndexRequestedEvent) -> None:
    task = asyncio.create_task(_bg_index_worker(event))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


async def _on_memory_delete_requested(event: MemoryDeleteRequestedEvent) -> None:
    """Remove deleted memories from memory_embeddings via an isolated short SQLite connection."""
    with suppress(aiosqlite.Error, OSError):
        async with get_db_connection() as db:
            if event.source_id is not None:
                await db.execute(
                    "DELETE FROM memory_embeddings WHERE source_type = ? AND source_id = ?",
                    (event.source_type, event.source_id),
                )
            elif event.conversation_id is not None:
                await db.execute(
                    "DELETE FROM memory_embeddings WHERE source_type = ? AND conversation_id = ?",
                    (event.source_type, event.conversation_id),
                )
            await db.commit()


async def wait_pending_index_tasks() -> None:
    """Await any active background indexing tasks (for deterministic tests)."""
    if _background_tasks:
        await asyncio.gather(*list(_background_tasks), return_exceptions=True)


def bind_vector_memory_events() -> None:
    """Register EventBus handlers for non-blocking memory indexing and deletion."""
    event_bus.subscribe(MemoryIndexRequestedEvent, _on_memory_index_requested)
    event_bus.subscribe(MemoryDeleteRequestedEvent, _on_memory_delete_requested)
