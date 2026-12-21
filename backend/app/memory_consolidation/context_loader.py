"""Context loaders and bracket-safe truncation for L4 dreaming prompt alignment."""

import json
from typing import Any

import aiosqlite

_BRACKET_PAIRS: dict[str, str] = {"(": ")", "（": "）", "[": "]", "【": "】", "「": "」", "『": "』"}
_CLOSERS = set(_BRACKET_PAIRS.values())
_SENTENCE_BREAKS = ("。", "！", "？", "\n", "!", "?", ";", "；")


def safe_truncate(text: str, limit: int = 600) -> str:
    """Truncate text cleanly without leaving unclosed brackets or mid-clause artifacts."""
    cleaned = (text or "").strip()
    if len(cleaned) <= limit:
        return cleaned
    chunk = cleaned[: max(1, limit - 1)]

    # Drop any trailing unclosed bracket segment so we never leave dangling '（...'
    stack: list[tuple[str, int]] = []
    for idx, ch in enumerate(chunk):
        if ch in _BRACKET_PAIRS:
            stack.append((_BRACKET_PAIRS[ch], idx))
        elif ch in _CLOSERS and stack and stack[-1][0] == ch:
            stack.pop()
    if stack:
        open_idx = stack[0][1]
        if open_idx >= max(8, limit // 4):
            chunk = chunk[:open_idx].rstrip(" 、,，:：-—")

    # Prefer ending at a natural sentence boundary within the trailing 35% window
    min_cut = int(len(chunk) * 0.65)
    best_cut = -1
    for sep in _SENTENCE_BREAKS:
        pos = chunk.rfind(sep)
        if pos >= min_cut and pos > best_cut:
            best_cut = pos
    if best_cut != -1:
        return chunk[: best_cut + 1].rstrip()

    return chunk.rstrip() + "…"


async def fetch_new_manual_diaries(
    db: aiosqlite.Connection,
    diary_watermark_at: str,
    *,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Load newly created or edited manual diary entries (excluding auto_digest)."""
    wm = (diary_watermark_at or "").strip()
    if wm:
        rows = await (
            await db.execute(
                """
                SELECT id, entry_date, title, mood, content, updated_at
                FROM diary_entries
                WHERE source != 'auto_digest' AND updated_at > ?
                ORDER BY updated_at ASC, id ASC
                LIMIT ?
                """,
                (wm, limit),
            )
        ).fetchall()
    else:
        rows = await (
            await db.execute(
                """
                SELECT id, entry_date, title, mood, content, updated_at
                FROM diary_entries
                WHERE source != 'auto_digest'
                ORDER BY updated_at ASC, id ASC
                LIMIT ?
                """,
                (limit,),
            )
        ).fetchall()
    return [dict(r) for r in rows]


async def count_pending_manual_diaries(
    db: aiosqlite.Connection,
    diary_watermark_at: str,
) -> int:
    """Count manual diary entries created or updated after the consolidation diary watermark."""
    wm = (diary_watermark_at or "").strip()
    if wm:
        row = await (
            await db.execute(
                "SELECT COUNT(*) AS cnt FROM diary_entries WHERE source != 'auto_digest' AND updated_at > ?",
                (wm,),
            )
        ).fetchone()
    else:
        row = await (
            await db.execute(
                "SELECT COUNT(*) AS cnt FROM diary_entries WHERE source != 'auto_digest'"
            )
        ).fetchone()
    return int(row["cnt"]) if row else 0


async def load_existing_memory_snapshot(db: aiosqlite.Connection) -> dict[str, str]:
    """Load compact SOUL, L1 facts, active policies, and people snapshots to prevent dream duplication."""
    p_row = await (
        await db.execute("SELECT name, content_md FROM personas WHERE is_active = 1 LIMIT 1")
    ).fetchone()
    soul_summary = (
        f"[{p_row['name']}]\n{safe_truncate(str(p_row['content_md'] or ''), 500)}"
        if p_row
        else "None"
    )

    fact_rows = await (
        await db.execute(
            """
            SELECT category, fact_key, fact_value, source
            FROM user_profile_facts
            WHERE status = 'active'
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END, updated_at DESC, id DESC
            LIMIT 60
            """
        )
    ).fetchall()
    facts_text = (
        "\n".join(
            f"- [{r['category']}] {r['fact_key']} ({r['source']}): {safe_truncate(str(r['fact_value']), 160)}"
            for r in fact_rows
        )
        or "None"
    )

    pol_rows = await (
        await db.execute(
            """
            SELECT category, policy_key, instruction, source
            FROM relationship_policies
            WHERE active = 1
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END,
                     confidence DESC, updated_at DESC, id DESC
            LIMIT 12
            """
        )
    ).fetchall()
    policies_text = (
        "\n".join(
            f"- [{r['category']}] {r['policy_key']} ({r['source']}): {safe_truncate(str(r['instruction']), 160)}"
            for r in pol_rows
        )
        or "None"
    )

    ppl_rows = await (
        await db.execute(
            """
            SELECT name, aliases_json, relationship, summary, source
            FROM people_entities
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END, updated_at DESC, id DESC
            LIMIT 40
            """
        )
    ).fetchall()
    ppl_lines: list[str] = []
    for r in ppl_rows:
        try:
            aliases = json.loads(str(r["aliases_json"] or "[]"))
            alias_str = f" (aliases: {', '.join(str(a) for a in aliases[:4])})" if isinstance(aliases, list) and aliases else ""
        except (json.JSONDecodeError, TypeError):
            alias_str = ""
        rel = str(r["relationship"] or "").strip()
        summ = safe_truncate(str(r["summary"] or ""), 120)
        ppl_lines.append(f"- {r['name']}{alias_str} [{rel or '未分類'}] ({r['source']}): {summ}")
    people_text = "\n".join(ppl_lines) or "None"

    return {
        "soul_summary": soul_summary,
        "facts_text": facts_text,
        "policies_text": policies_text,
        "people_text": people_text,
    }
