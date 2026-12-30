"""Semantic vector memory settings, Fernet key masking, endpoint resolver, and engine detection."""

import importlib
import importlib.util
import sqlite3
from dataclasses import dataclass
from typing import Literal

import aiosqlite

from app.agent.semantic_schemas import (
    SemanticMemoryConfigUpdate,
    SemanticMemoryStatusResponse,
    SemanticTestRequest,
)
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.llm.discovery import resolve_effective_api_key
from app.llm.embedding_client import pack_vector
from app.llm.roles import resolve_role_endpoint

SEMANTIC_SETTING_KEYS = (
    "semantic_memory_enabled",
    "semantic_auto_recall_enabled",
    "semantic_auto_recall_top_k",
    "semantic_auto_recall_min_score",
    "embedding_source_mode",
    "embedding_provider_id",
    "embedding_model",
    "role_embedding_provider_id",
    "role_embedding_model",
    "embedding_custom_base_url",
    "embedding_custom_api_key",
    "semantic_last_indexed_at",
    "semantic_last_error",
)


@dataclass(frozen=True, slots=True)
class SemanticRuntimeConfig:
    """Decrypted runtime configuration for optional L2 semantic vector memory."""

    enabled: bool
    auto_recall_enabled: bool
    auto_recall_top_k: int
    auto_recall_min_score: float
    source_mode: Literal["provider", "custom"]
    provider_id: int | None
    embedding_model: str
    custom_base_url: str
    custom_api_key: str
    last_indexed_at: str
    last_error: str


def is_masked_or_empty_secret(val: str | None) -> bool:
    """Return True if input is None, blank, contains '****', or consists only of '*' / '•'."""
    if val is None:
        return True
    cleaned = val.strip()
    return not cleaned or "****" in cleaned or all(ch in ("*", "•") for ch in cleaned)


def _parse_bool(raw: str, default: bool = False) -> bool:
    cleaned = raw.strip().lower()
    if cleaned in ("1", "true", "yes", "on"):
        return True
    if cleaned in ("0", "false", "no", "off"):
        return False
    return default


def _parse_num(raw: str, default: float, lo: float, hi: float) -> float:
    try:
        return max(lo, min(hi, float(raw.strip())))
    except (ValueError, AttributeError):
        return default


async def upsert_semantic_setting(
    db: aiosqlite.Connection,
    key: str,
    value: str,
    *,
    is_secret: bool = False,
) -> None:
    """Upsert a semantic setting into app_settings with optional Fernet encryption."""
    stored = encrypt_secret(value) if is_secret and value else value
    await db.execute(
        """
        INSERT INTO app_settings (key, value, is_secret, updated_at)
        VALUES (?, ?, ?, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET
            value = excluded.value, is_secret = excluded.is_secret, updated_at = datetime('now')
        """,
        (key, stored, 1 if is_secret else 0),
    )


async def get_semantic_runtime_config(db: aiosqlite.Connection) -> SemanticRuntimeConfig:
    """Load and decrypt semantic memory configuration from app_settings."""
    placeholders = ", ".join("?" for _ in SEMANTIC_SETTING_KEYS)
    cur = await db.execute(
        f"SELECT key, value, is_secret FROM app_settings WHERE key IN ({placeholders})",
        SEMANTIC_SETTING_KEYS,
    )
    m = {
        str(r["key"]): (decrypt_secret(str(r["value"] or "")) if r["is_secret"] else str(r["value"] or ""))
        for r in await cur.fetchall()
    }
    mode: Literal["provider", "custom"] = "custom" if m.get("embedding_source_mode", "").strip() == "custom" else "provider"
    raw_pid = (m["role_embedding_provider_id"] if "role_embedding_provider_id" in m else m.get("embedding_provider_id", "")).strip()
    provider_id = int(raw_pid) if raw_pid.isdigit() else None
    emb_model = (m["role_embedding_model"] if "role_embedding_model" in m else m.get("embedding_model", "")).strip()

    return SemanticRuntimeConfig(
        enabled=_parse_bool(m.get("semantic_memory_enabled", "false")),
        auto_recall_enabled=_parse_bool(m.get("semantic_auto_recall_enabled", "false")),
        auto_recall_top_k=int(_parse_num(m.get("semantic_auto_recall_top_k", "3"), 3, 1, 5)),
        auto_recall_min_score=round(_parse_num(m.get("semantic_auto_recall_min_score", "0.55"), 0.55, 0.30, 0.90), 4),
        source_mode=mode,
        provider_id=provider_id,
        embedding_model=emb_model,
        custom_base_url=m.get("embedding_custom_base_url", "").strip(),
        custom_api_key=m.get("embedding_custom_api_key", "").strip(),
        last_indexed_at=m.get("semantic_last_indexed_at", "").strip(),
        last_error=m.get("semantic_last_error", "").strip(),
    )


async def update_semantic_config(
    db: aiosqlite.Connection,
    payload: SemanticMemoryConfigUpdate,
) -> SemanticRuntimeConfig:
    """Persist semantic memory settings while preserving existing secret on masked/empty input."""
    prev_cfg = await get_semantic_runtime_config(db)
    auto_recall_val: str | None
    if payload.auto_recall_enabled is not None:
        auto_recall_val = "true" if payload.auto_recall_enabled else "false"
    elif payload.enabled is True and not prev_cfg.enabled:
        auto_recall_val = "true"
    else:
        auto_recall_val = None

    updates: dict[str, str | None] = {
        "semantic_memory_enabled": None if payload.enabled is None else ("true" if payload.enabled else "false"),
        "semantic_auto_recall_enabled": auto_recall_val,
        "semantic_auto_recall_top_k": None if payload.auto_recall_top_k is None else str(payload.auto_recall_top_k),
        "semantic_auto_recall_min_score": None if payload.auto_recall_min_score is None else f"{payload.auto_recall_min_score:.2f}",
        "embedding_source_mode": payload.source_mode,
        "embedding_provider_id": None if payload.provider_id is None else str(payload.provider_id),
        "role_embedding_provider_id": None if payload.provider_id is None else str(payload.provider_id),
        "embedding_model": None if payload.embedding_model is None else payload.embedding_model.strip(),
        "role_embedding_model": None if payload.embedding_model is None else payload.embedding_model.strip(),
        "embedding_custom_base_url": None if payload.custom_base_url is None else payload.custom_base_url.strip(),
    }
    for key, val in updates.items():
        if val is not None:
            await upsert_semantic_setting(db, key, val)
    if not is_masked_or_empty_secret(payload.custom_api_key):
        assert payload.custom_api_key is not None
        await upsert_semantic_setting(db, "embedding_custom_api_key", payload.custom_api_key.strip(), is_secret=True)
    await db.commit()
    return await get_semantic_runtime_config(db)


async def resolve_embedding_endpoint(
    db: aiosqlite.Connection,
    override: SemanticTestRequest | None = None,
) -> tuple[str, str, str]:
    """Resolve effective (base_url, api_key, model) via unified embedding role or custom mode."""
    cfg = await get_semantic_runtime_config(db)
    mode = override.source_mode if (override and override.source_mode) else cfg.source_mode
    model = override.embedding_model.strip() if (override and override.embedding_model is not None) else cfg.embedding_model

    if mode == "custom":
        base_url = override.custom_base_url.strip() if (override and override.custom_base_url is not None) else cfg.custom_base_url
        if override and not is_masked_or_empty_secret(override.custom_api_key):
            assert override.custom_api_key is not None
            raw_key = override.custom_api_key.strip()
        elif override and override.custom_base_url is not None and base_url.rstrip("/") != cfg.custom_base_url.rstrip("/"):
            raw_key = ""
        else:
            raw_key = cfg.custom_api_key
        return base_url, resolve_effective_api_key(base_url, raw_key), model

    ep = await resolve_role_endpoint(
        db,
        "embedding",
        override_provider_id=override.provider_id if override else None,
        override_model=override.embedding_model if override else None,
        provider_override_set=bool(override and override.provider_id is not None),
        model_override_set=bool(override and override.embedding_model is not None),
    )
    return ep.base_url, ep.api_key, ep.model


def detect_vector_engine() -> tuple[Literal["sqlite-vec", "python-cosine"], bool]:
    """Detect whether sqlite-vec C extension is available; gracefully degrade to python-cosine."""
    if importlib.util.find_spec("sqlite_vec") is None:
        return "python-cosine", False
    conn: sqlite3.Connection | None = None
    try:
        mod = importlib.import_module("sqlite_vec")
        conn = sqlite3.connect(":memory:")
        conn.enable_load_extension(True)
        mod.load(conn)
        conn.enable_load_extension(False)
        probe = pack_vector([1.0, 0.0])
        if conn.execute("SELECT vec_distance_cosine(?, ?)", (probe, probe)).fetchone() is not None:
            return "sqlite-vec", True
    except (ImportError, AttributeError, sqlite3.Error, OSError):
        pass
    finally:
        if conn is not None:
            conn.close()
    return "python-cosine", False


async def build_semantic_status(db: aiosqlite.Connection) -> SemanticMemoryStatusResponse:
    """Compute complete semantic memory status, indexed counts, and model mismatch count."""
    cfg = await get_semantic_runtime_config(db)
    engine_name, sqlite_vec_ok = detect_vector_engine()
    rows = await (await db.execute("SELECT source_type, COUNT(*) AS cnt FROM memory_embeddings GROUP BY source_type")).fetchall()
    counts = {str(r["source_type"]): int(r["cnt"]) for r in rows}
    indexed_messages = counts.get("message", 0)
    indexed_diaries = counts.get("diary", 0)
    total = indexed_messages + indexed_diaries

    mismatched = 0
    if total > 0:
        if not cfg.embedding_model:
            mismatched = total
        else:
            mm = await (await db.execute("SELECT COUNT(*) AS cnt FROM memory_embeddings WHERE model_name != ?", (cfg.embedding_model,))).fetchone()
            mismatched = int(mm["cnt"]) if mm else 0
            dims = await (
                await db.execute(
                    "SELECT dimensions, COUNT(*) AS cnt FROM memory_embeddings WHERE model_name = ? GROUP BY dimensions ORDER BY MAX(id) DESC",
                    (cfg.embedding_model,),
                )
            ).fetchall()
            if len(dims) > 1:
                mismatched += sum(int(r["cnt"]) for r in dims[1:])

    return SemanticMemoryStatusResponse(
        enabled=cfg.enabled,
        auto_recall_enabled=cfg.auto_recall_enabled,
        auto_recall_top_k=cfg.auto_recall_top_k,
        auto_recall_min_score=cfg.auto_recall_min_score,
        source_mode=cfg.source_mode,
        provider_id=cfg.provider_id,
        embedding_model=cfg.embedding_model,
        custom_base_url=cfg.custom_base_url,
        custom_api_key_masked=mask_secret(cfg.custom_api_key),
        vector_engine=engine_name,
        sqlite_vec_available=sqlite_vec_ok,
        indexed_messages=indexed_messages,
        indexed_diaries=indexed_diaries,
        mismatched_count=mismatched,
        last_indexed_at=cfg.last_indexed_at or None,
        last_error=cfg.last_error or None,
    )
