"""Layer-A persistence (facts, people, brief) and re-exports for L4 memory consolidation."""

import json
import logging
from datetime import datetime
from typing import Any

import aiosqlite

from app.agent.open_loops import create_open_loop, resolve_open_loop
from app.agent.tombstones import is_text_blocked_by_hashes, load_tombstone_hashes
from app.core.l1_hygiene import collect_persona_tokens, detect_persona_specific_l1_fact
from app.memory_consolidation.context_loader import safe_truncate
from app.memory_consolidation.interest_sync import apply_inferred_interests
from app.memory_consolidation.overview import (
    get_memory_overview,
    load_consolidation_config,
    save_consolidation_checkpoint,
    update_consolidation_config,
)
from app.memory_consolidation.policy_store import (
    VALID_POLICY_CATEGORIES,
    apply_inferred_policies,
)

logger = logging.getLogger("memory_consolidation.store")

__all__ = [
    "VALID_FACT_TYPES",
    "VALID_POLICY_CATEGORIES",
    "apply_inferred_facts",
    "apply_inferred_interests",
    "apply_inferred_open_loops",
    "apply_inferred_people",
    "apply_inferred_policies",
    "get_memory_overview",
    "load_consolidation_config",
    "save_consolidation_checkpoint",
    "save_memory_brief",
    "update_consolidation_config",
]

VALID_FACT_TYPES = {"fact", "preference", "commitment", "boundary"}


async def _resolve_tombstones(
    db: aiosqlite.Connection, tombstones: set[str] | None
) -> set[str]:
    return tombstones if tombstones is not None else await load_tombstone_hashes(db)


async def apply_inferred_facts(
    db: aiosqlite.Connection,
    facts: list[dict[str, Any]],
    *,
    supersede_keys: list[str] | None = None,
    tombstones: set[str] | None = None,
) -> int:
    """Upsert auto-inferred L1 facts (with expires_at & supersede_keys) protecting user_explicit."""
    hashes = await _resolve_tombstones(db, tombstones)
    personas = await collect_persona_tokens(db)
    count = 0

    for item in facts:
        if not isinstance(item, dict):
            continue
        category = str(item.get("category") or "preference").strip()[:64] or "preference"
        fact_key = str(item.get("fact_key") or "").strip()[:120]
        fact_value = safe_truncate(str(item.get("fact_value") or ""), 500)
        if not fact_key or not fact_value:
            continue
        is_persona_gag, _ = detect_persona_specific_l1_fact(
            fact_key, fact_value, personas, category=category
        )
        if is_persona_gag:
            logger.info("Skipped persona-specific L1 fact candidate: %s", fact_key)
            continue

        fact_type = str(item.get("fact_type") or "fact").strip().lower()
        if fact_type not in VALID_FACT_TYPES:
            fact_type = "fact"
        try:
            confidence = max(0.0, min(1.0, float(item.get("confidence", 0.75))))
        except (TypeError, ValueError):
            confidence = 0.75
        evidence = safe_truncate(str(item.get("evidence_quote") or ""), 240) or None
        raw_exp = item.get("expires_at")
        expires_at = str(raw_exp).strip()[:40] if isinstance(raw_exp, str) and raw_exp.strip() else None

        if is_text_blocked_by_hashes([category, fact_key, fact_value, evidence or ""], hashes):
            continue

        existing = await (
            await db.execute(
                "SELECT id, fact_value, previous_value, source FROM user_profile_facts "
                "WHERE category = ? AND fact_key = ?",
                (category, fact_key),
            )
        ).fetchone()
        if existing:
            if str(existing["source"] or "user_explicit") == "user_explicit":
                continue
            old_val = str(existing["fact_value"])
            prev_val = old_val if old_val != fact_value else existing["previous_value"]
            await db.execute(
                "UPDATE user_profile_facts SET fact_value = ?, previous_value = ?, fact_type = ?, "
                "source = 'auto_inferred', confidence = ?, status = 'active', evidence_quote = ?, "
                "expires_at = ?, updated_at = datetime('now') WHERE id = ?",
                (fact_value, prev_val, fact_type, confidence, evidence, expires_at, existing["id"]),
            )
        else:
            await db.execute(
                "INSERT INTO user_profile_facts (category, fact_key, fact_value, previous_value, "
                "fact_type, source, confidence, status, evidence_quote, expires_at, updated_at) "
                "VALUES (?, ?, ?, NULL, ?, 'auto_inferred', ?, 'active', ?, ?, datetime('now'))",
                (category, fact_key, fact_value, fact_type, confidence, evidence, expires_at),
            )
        count += 1

    clean_supersede = [str(k).strip() for k in (supersede_keys or []) if isinstance(k, str) and k.strip()]
    if clean_supersede:
        ph = ",".join("?" for _ in clean_supersede)
        await db.execute(
            f"UPDATE user_profile_facts SET status = 'superseded', updated_at = datetime('now') "
            f"WHERE fact_key IN ({ph}) AND source != 'user_explicit' AND status = 'active'",
            clean_supersede,
        )

    await db.commit()
    return count


async def apply_inferred_people(
    db: aiosqlite.Connection,
    people: list[dict[str, Any]],
    *,
    tombstones: set[str] | None = None,
) -> int:
    """Upsert auto-inferred people entities while STRICTLY protecting user_explicit rows."""
    hashes = await _resolve_tombstones(db, tombstones)
    count = 0
    for item in people:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()[:80]
        if not name:
            continue
        raw_aliases = item.get("aliases")
        aliases = [str(a).strip()[:40] for a in raw_aliases if str(a).strip()] if isinstance(raw_aliases, list) else []
        aliases_json = json.dumps(aliases[:6], ensure_ascii=False)
        relationship = str(item.get("relationship") or "").strip()[:80]
        summary = safe_truncate(str(item.get("summary") or ""), 300)
        notes = safe_truncate(str(item.get("notes") or ""), 500)

        if is_text_blocked_by_hashes([name, *aliases, relationship, summary, notes], hashes):
            continue

        existing = await (
            await db.execute("SELECT id, source FROM people_entities WHERE name = ?", (name,))
        ).fetchone()
        if existing:
            if str(existing["source"] or "") == "user_explicit":
                continue
            await db.execute(
                """
                UPDATE people_entities
                SET aliases_json = ?, relationship = ?, summary = ?, notes = ?,
                    source = 'auto_inferred', updated_at = datetime('now')
                WHERE id = ?
                """,
                (aliases_json, relationship, summary, notes, existing["id"]),
            )
        else:
            await db.execute(
                """
                INSERT INTO people_entities (
                    name, aliases_json, relationship, summary, notes, source, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'auto_inferred', datetime('now'))
                """,
                (name, aliases_json, relationship, summary, notes),
            )
        count += 1
    await db.commit()
    return count


async def save_memory_brief(
    db: aiosqlite.Connection,
    *,
    brief_md: str,
    watermark_msg_id: int,
    signals_processed: int,
    now_iso: str,
    tombstones: set[str] | None = None,
) -> bool:
    """Persist a safely truncated (<= 600 chars) Layer-3 rolling life brief."""
    cleaned = safe_truncate(brief_md or "", 600)
    if not cleaned:
        return False
    hashes = await _resolve_tombstones(db, tombstones)
    if is_text_blocked_by_hashes([cleaned], hashes):
        logger.info("Skipped memory_briefs write due to forgotten tombstone conflict.")
        return False
    await db.execute(
        """
        INSERT INTO memory_briefs (brief_md, watermark_message_id, signals_processed, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (cleaned, watermark_msg_id, signals_processed, now_iso),
    )
    await db.commit()
    return True


async def apply_inferred_open_loops(
    db: aiosqlite.Connection,
    new_loops: Any,
    resolve_ids: Any,
    *,
    default_persona_id: int | None = None,
    tombstones: set[str] | None = None,
    now_utc: datetime | None = None,
) -> tuple[int, int]:
    """Apply optional Track-A open-loop creations and resolutions with tombstone protection."""
    created_cnt = 0
    resolved_cnt = 0
    if isinstance(resolve_ids, list):
        for raw_id in resolve_ids:
            if isinstance(raw_id, int) or (isinstance(raw_id, str) and raw_id.strip().isdigit()):
                res = await resolve_open_loop(db, int(raw_id), "對話中已自然完結", now_utc=now_utc)
                if res is not None:
                    resolved_cnt += 1

    if not isinstance(new_loops, list) or not new_loops:
        return created_cnt, resolved_cnt

    hashes = await _resolve_tombstones(db, tombstones)
    for item in new_loops[:4]:
        if not isinstance(item, dict):
            continue
        title = safe_truncate(str(item.get("title") or ""), 60)
        note = safe_truncate(str(item.get("context_note") or ""), 180)
        if not title or is_text_blocked_by_hashes([title, note], hashes):
            continue
        cat = str(item.get("category") or "life").strip().lower()
        try:
            delay_h = max(1, min(168, int(item.get("follow_up_after_hours", 24))))
        except (TypeError, ValueError):
            delay_h = 24
        raw_exp_days = item.get("expires_in_days", 14)
        try:
            expires_days = max(1, min(30, int(14 if raw_exp_days is None else raw_exp_days)))
        except (TypeError, ValueError):
            expires_days = 14
        created = await create_open_loop(
            db,
            title=title,
            context_note=note,
            category=cat,
            follow_up_after_hours=delay_h,
            expires_in_days=expires_days,
            origin_persona_id=default_persona_id,
            now_utc=now_utc,
        )
        if created is not None:
            created_cnt += 1
    return created_cnt, resolved_cnt
