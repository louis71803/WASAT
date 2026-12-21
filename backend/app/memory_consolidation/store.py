"""Persistence and overview queries for L4 consolidation (strictly protecting user_explicit rows)."""

import json
import logging
from typing import Any

import aiosqlite

from app.agent.tombstones import is_text_blocked_by_hashes, load_tombstone_hashes
from app.memory_consolidation.context_loader import safe_truncate
from app.memory_consolidation.overview import (
    get_memory_overview,
    load_consolidation_config,
    save_consolidation_checkpoint,
    update_consolidation_config,
)

logger = logging.getLogger("memory_consolidation.store")

__all__ = [
    "apply_inferred_facts",
    "apply_inferred_people",
    "apply_inferred_policies",
    "get_memory_overview",
    "load_consolidation_config",
    "save_consolidation_checkpoint",
    "save_memory_brief",
    "update_consolidation_config",
]

VALID_FACT_TYPES = {"fact", "preference", "commitment", "boundary"}
VALID_POLICY_CATEGORIES = {"banter", "warmth", "style", "boundary"}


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
    count = 0

    for item in facts:
        if not isinstance(item, dict):
            continue
        category = str(item.get("category") or "preference").strip()[:64] or "preference"
        fact_key = str(item.get("fact_key") or "").strip()[:120]
        fact_value = safe_truncate(str(item.get("fact_value") or ""), 500)
        if not fact_key or not fact_value:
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


async def apply_inferred_policies(
    db: aiosqlite.Connection,
    policies: list[dict[str, Any]],
    *,
    max_active: int = 8,
    max_paused_auto: int = 5,
    tombstones: set[str] | None = None,
) -> int:
    """Upsert auto-inferred policies (protecting user_explicit, capping active <= 8 and paused auto <= 5)."""
    hashes = await _resolve_tombstones(db, tombstones)
    count = 0
    for item in policies:
        if not isinstance(item, dict):
            continue
        policy_key = str(item.get("policy_key") or "").strip()[:80]
        instruction = safe_truncate(str(item.get("instruction") or ""), 300)
        if not policy_key or not instruction:
            continue
        if is_text_blocked_by_hashes([policy_key, instruction], hashes):
            continue
        category = str(item.get("category") or "style").strip().lower()
        if category not in VALID_POLICY_CATEGORIES:
            category = "style"
        try:
            confidence = max(0.0, min(1.0, float(item.get("confidence", 0.7))))
        except (TypeError, ValueError):
            confidence = 0.7

        existing = await (
            await db.execute(
                "SELECT id, source FROM relationship_policies WHERE policy_key = ?",
                (policy_key,),
            )
        ).fetchone()
        if existing:
            if str(existing["source"] or "") == "user_explicit":
                continue
            await db.execute(
                "UPDATE relationship_policies SET category = ?, instruction = ?, source = 'auto_inferred', "
                "confidence = ?, active = 1, updated_at = datetime('now') WHERE id = ?",
                (category, instruction, confidence, existing["id"]),
            )
        else:
            await db.execute(
                "INSERT INTO relationship_policies (policy_key, category, instruction, source, confidence, active, updated_at) "
                "VALUES (?, ?, ?, 'auto_inferred', ?, 1, datetime('now'))",
                (policy_key, category, instruction, confidence),
            )
        count += 1

    active_rows = await (
        await db.execute(
            "SELECT id, source FROM relationship_policies WHERE active = 1 "
            "ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END, confidence DESC, updated_at DESC, id DESC"
        )
    ).fetchall()
    if len(active_rows) > max_active:
        overflow_ids = [int(r["id"]) for r in active_rows[max_active:] if str(r["source"] or "") != "user_explicit"]
        if overflow_ids:
            ph = ",".join("?" for _ in overflow_ids)
            await db.execute(f"UPDATE relationship_policies SET active = 0, updated_at = datetime('now') WHERE id IN ({ph})", overflow_ids)

    paused_auto = await (
        await db.execute(
            "SELECT id FROM relationship_policies WHERE active = 0 AND source = 'auto_inferred' "
            "ORDER BY updated_at DESC, id DESC"
        )
    ).fetchall()
    if len(paused_auto) > max_paused_auto:
        prune_ids = [int(r["id"]) for r in paused_auto[max_paused_auto:]]
        ph = ",".join("?" for _ in prune_ids)
        await db.execute(f"DELETE FROM relationship_policies WHERE id IN ({ph})", prune_ids)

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
