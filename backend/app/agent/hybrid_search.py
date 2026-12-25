"""Hybrid L2 memory search (FTS5/LIKE + vector cosine RRF) and optional auto-recall Top-K."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

import aiosqlite

from app.agent.persona import get_local_now
from app.agent.schemas import MemorySearchHit
from app.agent.semantic_config import get_semantic_runtime_config
from app.agent.tombstones import is_text_blocked_by_hashes, load_tombstone_hashes
from app.agent.vector_memory import search_vectors
from app.core.config import get_settings

RRF_K = 60
MIN_AUTO_RECALL_QUERY_LEN = 6
AUTO_RECALL_TIMEOUT_SEC = 4.0


@dataclass(slots=True)
class _Candidate:
    source_type: Literal["message", "diary"]
    source_id: int
    conversation_id: int
    role: str
    content: str
    created_at: str
    keyword_rank: int | None = None
    vector_rank: int | None = None
    similarity: float | None = None


async def _resolve_timezone(db: aiosqlite.Connection) -> str:
    try:
        row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
        if row and str(row["value"]).strip():
            return str(row["value"]).strip()
    except aiosqlite.Error:
        pass
    return get_settings().wasat_timezone


def _format_local_time(raw_ts: str, tz_name: str) -> str:
    cleaned = (raw_ts or "").strip()
    if not cleaned or (len(cleaned) == 10 and cleaned[4] == "-" and cleaned[7] == "-"):
        return cleaned
    try:
        local_dt, _ = get_local_now(tz_name, now_utc=datetime.fromisoformat(cleaned))
        return local_dt.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return cleaned


async def _fetch_conversation_persona_names(
    db: aiosqlite.Connection,
    conv_ids: set[int],
) -> dict[int, str]:
    """Batch-load persona names for a set of conversation IDs in a single SQL query."""
    valid_ids = [cid for cid in conv_ids if cid > 0]
    if not valid_ids:
        return {}
    ph = ", ".join("?" for _ in valid_ids)
    try:
        rows = await (
            await db.execute(
                f"""
                SELECT c.id, p.name
                FROM conversations c
                JOIN personas p ON p.id = c.persona_id
                WHERE c.id IN ({ph})
                """,
                valid_ids,
            )
        ).fetchall()
    except aiosqlite.OperationalError:
        return {}
    return {int(r["id"]): str(r["name"]).strip() for r in rows if str(r["name"] or "").strip()}


async def _keyword_search_messages(db: aiosqlite.Connection, cleaned: str, limit: int) -> list[_Candidate]:
    rows: list[aiosqlite.Row] = []
    if len(cleaned) >= 3:
        escaped = cleaned.replace('"', '""')
        try:
            cur = await db.execute(
                "SELECT m.id, m.conversation_id, m.role, m.content, m.created_at "
                "FROM messages_fts f JOIN messages m ON m.id = f.rowid "
                "WHERE messages_fts MATCH ? AND m.role IN ('user', 'assistant') "
                "ORDER BY m.id DESC LIMIT ?",
                (f'"{escaped}"', limit),
            )
            rows = list(await cur.fetchall())
        except aiosqlite.Error:
            rows = []

    if not rows:
        cur = await db.execute(
            """
            SELECT m.id, m.conversation_id, m.role, m.content, m.created_at
            FROM messages m
            LEFT JOIN conversations c ON c.id = m.conversation_id
            LEFT JOIN personas p ON p.id = c.persona_id
            WHERE (m.content LIKE ? OR p.name LIKE ?)
              AND m.role IN ('user', 'assistant')
            ORDER BY m.id DESC LIMIT ?
            """,
            (f"%{cleaned}%", f"%{cleaned}%", limit),
        )
        rows = list(await cur.fetchall())

    return [
        _Candidate("message", int(r["id"]), int(r["conversation_id"]), str(r["role"]), str(r["content"]), str(r["created_at"]))
        for r in rows
    ]


async def _keyword_search_diaries(db: aiosqlite.Connection, cleaned: str, limit: int) -> list[_Candidate]:
    rows: list[aiosqlite.Row] = []
    if len(cleaned) >= 3:
        escaped = cleaned.replace('"', '""')
        try:
            cur = await db.execute(
                "SELECT d.id, d.title, d.content, d.entry_date, d.created_at "
                "FROM diary_entries d JOIN diary_fts f ON d.id = f.rowid "
                "WHERE diary_fts MATCH ? ORDER BY d.entry_date DESC, d.id DESC LIMIT ?",
                (f'"{escaped}"', limit),
            )
            rows = list(await cur.fetchall())
        except aiosqlite.Error:
            rows = []

    if not rows:
        cur = await db.execute(
            "SELECT id, title, content, entry_date, created_at FROM diary_entries "
            "WHERE content LIKE ? OR title LIKE ? ORDER BY entry_date DESC, id DESC LIMIT ?",
            (f"%{cleaned}%", f"%{cleaned}%", limit),
        )
        rows = list(await cur.fetchall())

    out: list[_Candidate] = []
    for r in rows:
        title, body = str(r["title"] or "").strip(), str(r["content"] or "").strip()
        text = f"{title}\n{body}".strip() if title else body
        out.append(_Candidate("diary", int(r["id"]), 0, "diary", text, str(r["created_at"] or r["entry_date"])))
    return out


async def _hydrate_vector_hit(
    db: aiosqlite.Connection,
    source_type: str,
    source_id: int,
    fallback_conv_id: int | None,
    fallback_preview: str,
    fallback_created: str,
) -> _Candidate:
    if source_type == "diary":
        row = await (await db.execute("SELECT title, content, entry_date, created_at FROM diary_entries WHERE id = ?", (source_id,))).fetchone()
        if row:
            title, body = str(row["title"] or "").strip(), str(row["content"] or "").strip()
            return _Candidate("diary", source_id, 0, "diary", f"{title}\n{body}".strip() if title else body, str(row["created_at"] or row["entry_date"]))
        return _Candidate("diary", source_id, 0, "diary", fallback_preview, fallback_created)

    row = await (await db.execute("SELECT conversation_id, role, content, created_at FROM messages WHERE id = ?", (source_id,))).fetchone()
    if row:
        return _Candidate("message", source_id, int(row["conversation_id"]), str(row["role"]), str(row["content"]), str(row["created_at"]))
    return _Candidate("message", source_id, fallback_conv_id or 0, "user", fallback_preview, fallback_created)


async def hybrid_search_memories(
    db: aiosqlite.Connection,
    query: str,
    limit: int = 10,
) -> list[MemorySearchHit]:
    """Run FTS5/LIKE keyword search + optional vector search and merge via RRF (k=60)."""
    cleaned = query.strip()
    if not cleaned:
        return []

    safe_limit = max(1, min(50, limit))
    kw_messages = await _keyword_search_messages(db, cleaned, safe_limit)
    kw_diaries = await _keyword_search_diaries(db, cleaned, safe_limit)
    kw_combined = sorted([*kw_messages, *kw_diaries], key=lambda c: c.created_at, reverse=True)

    merged: dict[tuple[str, int], _Candidate] = {}
    for rank, cand in enumerate(kw_combined, start=1):
        cand.keyword_rank = rank
        merged[(cand.source_type, cand.source_id)] = cand

    cfg = await get_semantic_runtime_config(db)
    if cfg.enabled:
        vec_hits = await search_vectors(db, cleaned, limit=safe_limit * 2, min_score=0.35)
        for rank, vh in enumerate(vec_hits, start=1):
            key = (vh.source_type, vh.source_id)
            if key in merged:
                merged[key].vector_rank = rank
                merged[key].similarity = vh.similarity
            else:
                cand = await _hydrate_vector_hit(db, vh.source_type, vh.source_id, vh.conversation_id, vh.content_preview, vh.created_at)
                cand.vector_rank = rank
                cand.similarity = vh.similarity
                merged[key] = cand

    def _rrf_key(c: _Candidate) -> tuple[float, float, str]:
        score = (1.0 / (RRF_K + c.keyword_rank) if c.keyword_rank else 0.0) + (
            1.0 / (RRF_K + c.vector_rank) if c.vector_rank else 0.0
        )
        return (score, c.similarity or 0.0, c.created_at)

    tombstones = await load_tombstone_hashes(db)
    safe_candidates = [
        c for c in merged.values() if not is_text_blocked_by_hashes([c.content], tombstones)
    ]
    ranked = sorted(safe_candidates, key=_rrf_key, reverse=True)[:safe_limit]
    tz_name = await _resolve_timezone(db)
    persona_names = await _fetch_conversation_persona_names(
        db, {c.conversation_id for c in ranked if c.source_type == "message"}
    )

    hits: list[MemorySearchHit] = []
    for c in ranked:
        match_type: Literal["keyword", "semantic", "hybrid"] = (
            "hybrid" if (c.keyword_rank and c.vector_rank) else ("semantic" if c.vector_rank else "keyword")
        )
        hits.append(
            MemorySearchHit(
                message_id=c.source_id,
                conversation_id=c.conversation_id,
                role=c.role,
                content=c.content,
                created_at=_format_local_time(c.created_at, tz_name),
                source_type=c.source_type,
                match_type=match_type,
                similarity=c.similarity,
                persona_name=persona_names.get(c.conversation_id) if c.source_type == "message" else None,
            )
        )
    return hits


async def build_auto_recall_block(
    db: aiosqlite.Connection,
    user_message: str,
    current_conv_id: int,
    recent_message_ids: set[int] | None = None,
) -> str:
    """Optionally auto-recall Top-K relevant historical memories for System Prompt injection."""
    cleaned = user_message.strip()
    if len(cleaned) < MIN_AUTO_RECALL_QUERY_LEN:
        return ""

    cfg = await get_semantic_runtime_config(db)
    if not (cfg.enabled and cfg.auto_recall_enabled):
        return ""

    excluded_ids = set(recent_message_ids or set())
    if not excluded_ids:
        cur = await db.execute(
            "SELECT id FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT 40",
            (current_conv_id,),
        )
        excluded_ids = {int(r["id"]) for r in await cur.fetchall()}

    hits = await search_vectors(
        db,
        cleaned,
        limit=cfg.auto_recall_top_k,
        min_score=cfg.auto_recall_min_score,
        exclude_recent_message_ids=excluded_ids,
        timeout=AUTO_RECALL_TIMEOUT_SEC,
    )
    if not hits:
        return ""
    tombstones = await load_tombstone_hashes(db)
    hits = [h for h in hits if not is_text_blocked_by_hashes([h.content_preview], tombstones)]
    if not hits:
        return ""

    tz_name = await _resolve_timezone(db)
    persona_names = await _fetch_conversation_persona_names(
        db, {h.conversation_id for h in hits if h.source_type == "message" and h.conversation_id}
    )
    lines: list[str] = []
    for h in hits:
        if h.source_type == "diary":
            src_label = "Diary"
        else:
            p_name = persona_names.get(h.conversation_id or 0)
            src_label = f"Chat · 與 {p_name} 的對話" if p_name else "Chat"
        snippet = h.content_preview.replace("\n", " ")[:180]
        lines.append(f"- [{_format_local_time(h.created_at, tz_name)} | {src_label} | {round(h.similarity * 100)}%] {snippet}")
    return (
        "## Recalled Relevant Memories (Auto-Retrieved)\n"
        "(Read-only historical facts; if a snippet is from another companion, keep YOUR OWN persona voice and never mimic their catchphrases.)\n"
        + "\n".join(lines)
    )
