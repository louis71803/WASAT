"""FastAPI router for /api/v1/agent/memory/semantic/*."""

import time
from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends

from app.agent.semantic_config import (
    build_semantic_status,
    resolve_embedding_endpoint,
    update_semantic_config,
)
from app.agent.semantic_schemas import (
    SemanticClearResponse,
    SemanticMemoryConfigUpdate,
    SemanticMemoryStatusResponse,
    SemanticReindexRequest,
    SemanticReindexResponse,
    SemanticTestRequest,
    SemanticTestResponse,
)
from app.agent.vector_memory import clear_all_embeddings, reindex_all_memories
from app.core.database import get_db
from app.llm.embedding_client import EmbeddingClientError, embed_texts

router = APIRouter(prefix="/api/v1/agent/memory/semantic", tags=["semantic-memory"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/status", response_model=SemanticMemoryStatusResponse)
async def get_semantic_memory_status(db: DbConn) -> SemanticMemoryStatusResponse:
    """Return semantic memory settings (masked key), detected vector engine, and index counters."""
    return await build_semantic_status(db)


@router.put("/config", response_model=SemanticMemoryStatusResponse)
async def put_semantic_memory_config(
    payload: SemanticMemoryConfigUpdate,
    db: DbConn,
) -> SemanticMemoryStatusResponse:
    """Update semantic memory settings with strict secret mask preservation."""
    await update_semantic_config(db, payload)
    return await build_semantic_status(db)


@router.post("/test", response_model=SemanticTestResponse)
async def test_semantic_embedding_endpoint(
    db: DbConn,
    payload: SemanticTestRequest | None = None,
) -> SemanticTestResponse:
    """Probe the /embeddings endpoint (with optional inline form overrides) and report vector dimension."""
    base_url, api_key, model = await resolve_embedding_endpoint(db, override=payload)
    if not base_url:
        return SemanticTestResponse(ok=False, message="Embedding Base URL 尚未設定。")
    if not model:
        return SemanticTestResponse(ok=False, message="Embedding 模型名稱尚未設定。")

    started = time.perf_counter()
    try:
        vectors = await embed_texts(
            base_url=base_url,
            api_key=api_key,
            model=model,
            texts=["W.A.S.A.T. semantic memory probe"],
            timeout=10.0,
        )
    except EmbeddingClientError as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return SemanticTestResponse(ok=False, latency_ms=elapsed_ms, message=exc.message)

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    dims = len(vectors[0]) if vectors else 0
    return SemanticTestResponse(
        ok=True,
        dimensions=dims,
        latency_ms=elapsed_ms,
        message=f"連線成功！模型 {model} 回傳 {dims} 維向量（{elapsed_ms} ms）。",
    )


@router.post("/reindex", response_model=SemanticReindexResponse)
async def reindex_semantic_memory(
    db: DbConn,
    payload: SemanticReindexRequest | None = None,
) -> SemanticReindexResponse:
    """Incrementally backfill missing/mismatched vectors or perform a full rebuild."""
    full_rebuild = payload.full_rebuild if payload is not None else False
    return await reindex_all_memories(db, full_rebuild=full_rebuild)


@router.delete("/index", response_model=SemanticClearResponse)
async def clear_semantic_memory_index(db: DbConn) -> SemanticClearResponse:
    """Delete all stored vector embeddings."""
    deleted = await clear_all_embeddings(db)
    return SemanticClearResponse(deleted=deleted)
