"""Irreversible SHA-256 hash tombstones preventing L4 dreaming from resurrecting forgotten topics."""

import hashlib
import json
import re
from typing import Any

import aiosqlite

_DELIM_RE = re.compile(r"[,，、;；|/\r\n\t]+")
_TOKEN_RE = re.compile(r"[0-9a-zA-Z_\u3400-\u4dbf\u4e00-\u9fff]+")
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
_MAX_SLIDING_LEN = 16


def normalize_text(text: str) -> str:
    """Lowercase and collapse whitespace for deterministic tombstone hashing."""
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def normalize_and_hash(text: str) -> str:
    """Normalize text and return its hex-encoded SHA-256 digest."""
    norm = normalize_text(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def split_topic_phrases(text: str) -> list[str]:
    """Split a topic or keyword string by common delimiters into normalized phrases."""
    seen: set[str] = set()
    phrases: list[str] = []
    full = normalize_text(text)
    if full:
        seen.add(full)
        phrases.append(full)
    for part in _DELIM_RE.split(text or ""):
        norm = normalize_text(part)
        if len(norm) >= 2 and norm not in seen:
            seen.add(norm)
            phrases.append(norm)
    return phrases


def extract_topic_hashes(
    topic: str,
    extra_keywords: list[str] | None = None,
) -> tuple[str, list[str]]:
    """Return (topic_hash, deduplicated keyword_hashes) without persisting any plaintext."""
    topic_hash = normalize_and_hash(topic)
    hashes: list[str] = [topic_hash]
    seen: set[str] = {topic_hash}

    candidates = split_topic_phrases(topic)
    for kw in extra_keywords or []:
        candidates.extend(split_topic_phrases(kw))

    for phrase in candidates:
        digest = normalize_and_hash(phrase)
        if digest not in seen:
            seen.add(digest)
            hashes.append(digest)
    return topic_hash, hashes


def _iter_candidate_substrings(text: str) -> set[str]:
    """Generate normalized candidate strings/ngrams to test against tombstone hashes."""
    norm = normalize_text(text)
    if not norm:
        return set()
    out: set[str] = {norm}
    tokens = _TOKEN_RE.findall(norm)
    for i, tok in enumerate(tokens):
        if len(tok) >= 2:
            out.add(tok)
        # Multi-word phrases (2..4 words) for Latin/mixed topics like "project alpha"
        for span in (2, 3, 4):
            if i + span <= len(tokens):
                out.add(" ".join(tokens[i : i + span]))
        # Sliding substrings for runs containing CJK characters (no spaces between words)
        if _CJK_RE.search(tok):
            tlen = len(tok)
            max_w = min(_MAX_SLIDING_LEN, tlen)
            for start in range(tlen):
                end_cap = min(tlen, start + max_w)
                for end in range(start + 2, end_cap + 1):
                    out.add(tok[start:end])
    return out


async def load_tombstone_hashes(db: aiosqlite.Connection) -> set[str]:
    """Load all active SHA-256 hashes from forgotten_tombstones."""
    rows = await (
        await db.execute("SELECT topic_hash, keyword_hashes_json FROM forgotten_tombstones")
    ).fetchall()
    hashes: set[str] = set()
    for row in rows:
        th = str(row["topic_hash"] or "").strip()
        if th:
            hashes.add(th)
        try:
            kw_list = json.loads(str(row["keyword_hashes_json"] or "[]"))
            if isinstance(kw_list, list):
                for item in kw_list:
                    if isinstance(item, str) and item.strip():
                        hashes.add(item.strip())
        except (json.JSONDecodeError, TypeError):
            continue
    return hashes


def is_text_blocked_by_hashes(
    candidate_texts: list[str],
    tombstones: set[str],
) -> bool:
    """Pure in-memory check against a preloaded tombstone hash set (zero DB queries)."""
    if not tombstones:
        return False
    for raw in candidate_texts:
        if not raw or not raw.strip():
            continue
        for sub in _iter_candidate_substrings(raw):
            if hashlib.sha256(sub.encode("utf-8")).hexdigest() in tombstones:
                return True
    return False


async def is_blocked_by_tombstones(
    db: aiosqlite.Connection,
    candidate_texts: list[str],
    *,
    tombstones: set[str] | None = None,
) -> bool:
    """Return True if any candidate text or extracted sub-phrase matches a forgotten tombstone."""
    hashes = tombstones if tombstones is not None else await load_tombstone_hashes(db)
    return is_text_blocked_by_hashes(candidate_texts, hashes)


async def list_tombstones(db: aiosqlite.Connection) -> list[dict[str, Any]]:
    """Return sanitized tombstone entries (id, scope_summary, created_at) with zero plaintext."""
    rows = await (
        await db.execute(
            "SELECT id, scope_summary, created_at FROM forgotten_tombstones ORDER BY id DESC LIMIT 100"
        )
    ).fetchall()
    return [
        {
            "id": int(r["id"]),
            "scope_summary": str(r["scope_summary"] or ""),
            "created_at": str(r["created_at"]),
        }
        for r in rows
    ]


async def upsert_tombstone(
    db: aiosqlite.Connection,
    topic_hash: str,
    keyword_hashes: list[str],
    scope_summary: str,
    now_iso: str,
) -> bool:
    """Insert or merge an irreversible hash tombstone (zero plaintext) and verify persistence."""
    existing = await (
        await db.execute(
            "SELECT id, keyword_hashes_json FROM forgotten_tombstones WHERE topic_hash = ?",
            (topic_hash,),
        )
    ).fetchone()
    if existing:
        try:
            old_hashes = json.loads(str(existing["keyword_hashes_json"] or "[]"))
            if not isinstance(old_hashes, list):
                old_hashes = []
        except (json.JSONDecodeError, TypeError):
            old_hashes = []
        merged = list(dict.fromkeys([*(str(h) for h in old_hashes), *keyword_hashes]))
        await db.execute(
            "UPDATE forgotten_tombstones SET keyword_hashes_json = ?, scope_summary = ? WHERE id = ?",
            (json.dumps(merged), scope_summary, existing["id"]),
        )
    else:
        await db.execute(
            """
            INSERT OR IGNORE INTO forgotten_tombstones (
                topic_hash, keyword_hashes_json, scope_summary, created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (topic_hash, json.dumps(keyword_hashes), scope_summary, now_iso),
        )
    chk = await (
        await db.execute("SELECT id FROM forgotten_tombstones WHERE topic_hash = ?", (topic_hash,))
    ).fetchone()
    return chk is not None
