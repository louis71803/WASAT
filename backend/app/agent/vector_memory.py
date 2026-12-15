"""Dual-engine vector similarity search (sqlite-vec C acceleration + Python cosine fallback)."""

import importlib
import sqlite3
from dataclasses import dataclass

import aiosqlite

from app.agent.semantic_config import (
    detect_vector_engine,
    get_semantic_runtime_config,
    resolve_embedding_endpoint,
)
from app.agent.vector_index import (
    MIN_MESSAGE_INDEX_LEN,
    bind_vector_memory_events,
    clear_all_embeddings,
    index_single_memory,
    record_semantic_error,
    reindex_all_memories,
    wait_pending_index_tasks,
)
from app.llm.embedding_client import (
    EmbeddingClientError,
    cosine_similarity,
    embed_texts,
    pack_vector,
    unpack_vector,
)

__all__ = [
    "MIN_MESSAGE_INDEX_LEN",
    "VectorSearchHit",
    "bind_vector_memory_events",
    "clear_all_embeddings",
    "index_single_memory",
    "reindex_all_memories",
    "search_vectors",
    "wait_pending_index_tasks",
]


@dataclass(frozen=True, slots=True)
class VectorSearchHit:
    """Single vector similarity match from memory_embeddings."""

    source_type: str
    source_id: int
    conversation_id: int | None
    content_preview: str
    similarity: float
    created_at: str


async def _search_with_sqlite_vec(
    db: aiosqlite.Connection,
    query_blob: bytes,
    model_name: str,
    dimensions: int,
    overfetch: int,
) -> list[tuple[str, int, int | None, str, float, str]] | None:
    """Run SQL cosine similarity via sqlite-vec extension; return None on any fallback condition."""
    try:
        mod = importlib.import_module("sqlite_vec")
        ext_path = mod.loadable_path()
        await db.enable_load_extension(True)
        try:
            await db.load_extension(ext_path)
        finally:
            await db.enable_load_extension(False)
        cur = await db.execute(
            """
            SELECT source_type, source_id, conversation_id, content_preview, created_at,
                   (1.0 - vec_distance_cosine(embedding_blob, ?)) AS sim
            FROM memory_embeddings
            WHERE model_name = ? AND dimensions = ?
            ORDER BY sim DESC
            LIMIT ?
            """,
            (query_blob, model_name, dimensions, overfetch),
        )
        return [
            (
                str(r["source_type"]),
                int(r["source_id"]),
                int(r["conversation_id"]) if r["conversation_id"] is not None else None,
                str(r["content_preview"]),
                float(r["sim"]) if r["sim"] is not None else 0.0,
                str(r["created_at"]),
            )
            for r in await cur.fetchall()
        ]
    except (ImportError, AttributeError, sqlite3.Error, aiosqlite.Error, OSError):
        return None


async def search_vectors(
    db: aiosqlite.Connection,
    query_text: str,
    limit: int = 10,
    min_score: float = 0.35,
    exclude_conversation_id: int | None = None,
    exclude_recent_message_ids: set[int] | None = None,
    timeout: float = 15.0,
) -> list[VectorSearchHit]:
    """Search memory_embeddings matching (model_name, dimensions) with graceful error fallback."""
    cleaned = query_text.strip()
    if not cleaned:
        return []

    cfg = await get_semantic_runtime_config(db)
    if not cfg.enabled:
        return []

    base_url, api_key, model = await resolve_embedding_endpoint(db)
    if not base_url or not model:
        return []

    try:
        vectors = await embed_texts(base_url, api_key, model, [cleaned], timeout=timeout)
    except (EmbeddingClientError, TimeoutError) as exc:
        err_text = exc.message if isinstance(exc, EmbeddingClientError) else str(exc)
        await record_semantic_error(db, err_text)
        return []

    query_vec = vectors[0]
    dim = len(query_vec)
    excluded_ids = exclude_recent_message_ids or set()
    safe_limit = max(1, min(50, limit))

    scored_rows: list[tuple[str, int, int | None, str, float, str]] | None = None
    _, sqlite_vec_ok = detect_vector_engine()
    if sqlite_vec_ok:
        scored_rows = await _search_with_sqlite_vec(
            db, pack_vector(query_vec), model, dim, safe_limit + len(excluded_ids) + 40
        )

    if scored_rows is None:
        cur = await db.execute(
            """
            SELECT source_type, source_id, conversation_id, content_preview, embedding_blob, created_at
            FROM memory_embeddings
            WHERE model_name = ? AND dimensions = ?
            """,
            (model, dim),
        )
        scored_rows = []
        for r in await cur.fetchall():
            sim = cosine_similarity(query_vec, unpack_vector(bytes(r["embedding_blob"])))
            scored_rows.append(
                (
                    str(r["source_type"]),
                    int(r["source_id"]),
                    int(r["conversation_id"]) if r["conversation_id"] is not None else None,
                    str(r["content_preview"]),
                    sim,
                    str(r["created_at"]),
                )
            )
        scored_rows.sort(key=lambda item: item[4], reverse=True)

    hits: list[VectorSearchHit] = []
    for src_type, src_id, conv_id, preview, sim, created in scored_rows:
        if sim < min_score:
            continue
        if src_type == "message":
            if exclude_conversation_id is not None and conv_id == exclude_conversation_id:
                continue
            if src_id in excluded_ids:
                continue
        hits.append(
            VectorSearchHit(
                source_type=src_type,
                source_id=src_id,
                conversation_id=conv_id,
                content_preview=preview,
                similarity=round(sim, 4),
                created_at=created,
            )
        )
        if len(hits) >= safe_limit:
            break
    return hits
