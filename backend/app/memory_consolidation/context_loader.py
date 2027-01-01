"""Context loaders and bracket-safe truncation for dual-track L4 dreaming alignment."""

import json
from typing import Any

import aiosqlite

from app.core.persona_vars import render_persona_text

_BRACKET_PAIRS: dict[str, str] = {"(": ")", "（": "）", "[": "]", "【": "】", "「": "」", "『": "』"}
_CLOSERS = set(_BRACKET_PAIRS.values())
_SENTENCE_BREAKS = ("。", "！", "？", "\n", "!", "?", ";", "；")


def safe_truncate(text: str, limit: int = 600) -> str:
    """Truncate text cleanly without leaving unclosed brackets or mid-clause artifacts."""
    cleaned = (text or "").strip()
    if len(cleaned) <= limit:
        return cleaned
    chunk = cleaned[: max(1, limit - 1)]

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
            await db.execute("SELECT COUNT(*) AS cnt FROM diary_entries WHERE source != 'auto_digest'")
        ).fetchone()
    return int(row["cnt"]) if row else 0


async def load_existing_memory_snapshot(db: aiosqlite.Connection) -> dict[str, str]:
    """Load persona-neutral Layer-A snapshots (L1 facts + people; intentionally excludes SOUL & policies)."""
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
            alias_str = (
                f" (aliases: {', '.join(str(a) for a in aliases[:4])})"
                if isinstance(aliases, list) and aliases
                else ""
            )
        except (json.JSONDecodeError, TypeError):
            alias_str = ""
        rel = str(r["relationship"] or "").strip()
        summ = safe_truncate(str(r["summary"] or ""), 120)
        ppl_lines.append(f"- {r['name']}{alias_str} [{rel or '未分類'}] ({r['source']}): {summ}")
    people_text = "\n".join(ppl_lines) or "None"

    loop_lines: list[str] = []
    try:
        loop_rows = await (
            await db.execute(
                """
                SELECT id, title, context_note
                FROM open_loops
                WHERE status IN ('open', 'followed_up')
                ORDER BY follow_up_after ASC, id DESC
                LIMIT 8
                """
            )
        ).fetchall()
        for r in loop_rows:
            note = safe_truncate(str(r["context_note"] or ""), 80)
            suffix = f" ({note})" if note else ""
            loop_lines.append(f"- [#{int(r['id'])}] {safe_truncate(str(r['title'] or ''), 60)}{suffix}")
    except aiosqlite.OperationalError:
        loop_lines = []
    open_loops_text = "\n".join(loop_lines) or "None"

    seed_parts: list[str] = []
    try:
        seed_rows = await (
            await db.execute(
                "SELECT topic, affinity_score FROM interest_seeds WHERE muted = 0 "
                "ORDER BY affinity_score DESC, updated_at DESC LIMIT 10"
            )
        ).fetchall()
        seed_parts = [f"{r['topic']}({float(r['affinity_score']):.1f})" for r in seed_rows if str(r["topic"] or "").strip()]
    except aiosqlite.OperationalError:
        seed_parts = []
    interest_seeds_text = f"既有興趣種子：{'、'.join(seed_parts)}" if seed_parts else "None"

    return {
        "facts_text": facts_text,
        "people_text": people_text,
        "open_loops_text": open_loops_text,
        "interest_seeds_text": interest_seeds_text,
    }


async def load_persona_policy_snapshot(
    db: aiosqlite.Connection,
    persona_id: int,
) -> tuple[str, str, str]:
    """Load isolated Layer-B snapshot (persona_name, SOUL summary, existing policies) for one persona_id."""
    p_row = await (
        await db.execute("SELECT name, content_md FROM personas WHERE id = ?", (persona_id,))
    ).fetchone()
    if p_row:
        persona_name = str(p_row["name"] or f"Persona #{persona_id}").strip()
        rendered_soul = await render_persona_text(
            db, str(p_row["content_md"] or ""), fallback_bot_name=persona_name
        )
        soul_summary = f"[{persona_name}]\n{safe_truncate(rendered_soul, 500)}"
    else:
        persona_name = f"Persona #{persona_id}"
        soul_summary = "None"

    pol_rows = await (
        await db.execute(
            """
            SELECT category, policy_key, instruction, source
            FROM relationship_policies
            WHERE persona_id = ? AND active = 1
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END,
                     confidence DESC, updated_at DESC, id DESC
            LIMIT 12
            """,
            (persona_id,),
        )
    ).fetchall()
    policies_text = (
        "\n".join(
            f"- [{r['category']}] {r['policy_key']} ({r['source']}): {safe_truncate(str(r['instruction']), 160)}"
            for r in pol_rows
        )
        or "None"
    )
    return persona_name, soul_summary, policies_text
