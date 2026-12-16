"""Persistence and overview queries for L4 consolidation (strictly protecting user_explicit rows)."""

import json
from typing import Any

import aiosqlite

from app.agent.tombstones import is_blocked_by_tombstones
from app.memory_consolidation.overview import (
    get_memory_overview,
    load_consolidation_config,
    save_consolidation_checkpoint,
)

__all__ = [
    "apply_inferred_facts",
    "apply_inferred_people",
    "apply_inferred_policies",
    "get_memory_overview",
    "load_consolidation_config",
    "save_consolidation_checkpoint",
    "save_memory_brief",
]

VALID_FACT_TYPES = {"fact", "preference", "commitment", "boundary"}
VALID_POLICY_CATEGORIES = {"banter", "warmth", "style", "boundary"}


async def apply_inferred_facts(
    db: aiosqlite.Connection,
    facts: list[dict[str, Any]],
) -> int:
    """Upsert auto-inferred L1 facts while STRICTLY skipping any user_explicit fact."""
    count = 0
    for item in facts:
        if not isinstance(item, dict):
            continue
        category = str(item.get("category") or "preference").strip()[:64] or "preference"
        fact_key = str(item.get("fact_key") or "").strip()[:120]
        fact_value = str(item.get("fact_value") or "").strip()[:500]
        if not fact_key or not fact_value:
            continue

        fact_type = str(item.get("fact_type") or "fact").strip().lower()
        if fact_type not in VALID_FACT_TYPES:
            fact_type = "fact"
        try:
            confidence = max(0.0, min(1.0, float(item.get("confidence", 0.75))))
        except (TypeError, ValueError):
            confidence = 0.75
        evidence = str(item.get("evidence_quote") or "").strip()[:240] or None

        if await is_blocked_by_tombstones(db, [category, fact_key, fact_value, evidence or ""]):
            continue

        existing = await (
            await db.execute(
                "SELECT id, fact_value, previous_value, source FROM user_profile_facts "
                "WHERE category = ? AND fact_key = ?",
                (category, fact_key),
            )
        ).fetchone()
        if existing:
            # IRON RULE: Never overwrite user_explicit facts
            if str(existing["source"] or "user_explicit") == "user_explicit":
                continue
            old_val = str(existing["fact_value"])
            prev_val = old_val if old_val != fact_value else existing["previous_value"]
            await db.execute(
                """
                UPDATE user_profile_facts
                SET fact_value = ?, previous_value = ?, fact_type = ?,
                    source = 'auto_inferred', confidence = ?, status = 'active',
                    evidence_quote = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (fact_value, prev_val, fact_type, confidence, evidence, existing["id"]),
            )
        else:
            await db.execute(
                """
                INSERT INTO user_profile_facts (
                    category, fact_key, fact_value, previous_value,
                    fact_type, source, confidence, status, evidence_quote, updated_at
                )
                VALUES (?, ?, ?, NULL, ?, 'auto_inferred', ?, 'active', ?, datetime('now'))
                """,
                (category, fact_key, fact_value, fact_type, confidence, evidence),
            )
        count += 1
    await db.commit()
    return count


async def apply_inferred_people(
    db: aiosqlite.Connection,
    people: list[dict[str, Any]],
) -> int:
    """Upsert auto-inferred people entities while STRICTLY protecting user_explicit rows."""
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
        summary = str(item.get("summary") or "").strip()[:300]
        notes = str(item.get("notes") or "").strip()[:500]

        if await is_blocked_by_tombstones(db, [name, *aliases, relationship, summary, notes]):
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
) -> int:
    """Upsert auto-inferred relationship policies (protecting user_explicit, capping active <= 8)."""
    count = 0
    for item in policies:
        if not isinstance(item, dict):
            continue
        policy_key = str(item.get("policy_key") or "").strip()[:80]
        instruction = str(item.get("instruction") or "").strip()[:300]
        if not policy_key or not instruction:
            continue
        if await is_blocked_by_tombstones(db, [policy_key, instruction]):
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
                """
                UPDATE relationship_policies
                SET category = ?, instruction = ?, source = 'auto_inferred',
                    confidence = ?, active = 1, updated_at = datetime('now')
                WHERE id = ?
                """,
                (category, instruction, confidence, existing["id"]),
            )
        else:
            await db.execute(
                """
                INSERT INTO relationship_policies (
                    policy_key, category, instruction, source, confidence, active, updated_at
                )
                VALUES (?, ?, ?, 'auto_inferred', ?, 1, datetime('now'))
                """,
                (policy_key, category, instruction, confidence),
            )
        count += 1

    # Enforce active cap <= max_active (deactivate excess lowest-priority auto_inferred rows)
    active_rows = await (
        await db.execute(
            """
            SELECT id, source FROM relationship_policies
            WHERE active = 1
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END,
                     confidence DESC,
                     updated_at DESC,
                     id DESC
            """
        )
    ).fetchall()
    if len(active_rows) > max_active:
        overflow_ids = [
            int(r["id"]) for r in active_rows[max_active:] if str(r["source"] or "") != "user_explicit"
        ]
        if overflow_ids:
            ph = ",".join("?" for _ in overflow_ids)
            await db.execute(f"UPDATE relationship_policies SET active = 0 WHERE id IN ({ph})", overflow_ids)

    await db.commit()
    return count


async def save_memory_brief(
    db: aiosqlite.Connection,
    *,
    brief_md: str,
    watermark_msg_id: int,
    signals_processed: int,
    now_iso: str,
) -> bool:
    """Persist a truncated (<= 600 chars) Layer-3 rolling life brief."""
    cleaned = (brief_md or "").strip()[:600]
    if not cleaned:
        return False
    if await is_blocked_by_tombstones(db, [cleaned]):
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
