"""Per-persona Layer-5 relationship policy persistence, 8-active cap, and paused GC."""

from typing import Any

import aiosqlite

from app.agent.persona import resolve_active_persona_id
from app.agent.tombstones import is_text_blocked_by_hashes, load_tombstone_hashes
from app.memory_consolidation.context_loader import safe_truncate

VALID_POLICY_CATEGORIES = {"banter", "warmth", "style", "boundary"}


async def apply_inferred_policies(
    db: aiosqlite.Connection,
    policies: list[dict[str, Any]],
    *,
    persona_id: int | None = None,
    max_active: int = 8,
    max_paused_auto: int = 5,
    tombstones: set[str] | None = None,
) -> int:
    """Upsert auto-inferred policies strictly isolated per persona_id (protecting user_explicit)."""
    hashes = tombstones if tombstones is not None else await load_tombstone_hashes(db)
    target_pid = persona_id if persona_id is not None else await resolve_active_persona_id(db)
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
                "SELECT id, source FROM relationship_policies WHERE persona_id = ? AND policy_key = ?",
                (target_pid, policy_key),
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
                    persona_id, policy_key, category, instruction,
                    source, confidence, active, updated_at
                )
                VALUES (?, ?, ?, ?, 'auto_inferred', ?, 1, datetime('now'))
                """,
                (target_pid, policy_key, category, instruction, confidence),
            )
        count += 1

    # Cap active policies strictly within target_pid (never evict another persona's policies)
    active_rows = await (
        await db.execute(
            """
            SELECT id, source FROM relationship_policies
            WHERE persona_id = ? AND active = 1
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END,
                     confidence DESC, updated_at DESC, id DESC
            """,
            (target_pid,),
        )
    ).fetchall()
    if len(active_rows) > max_active:
        overflow_ids = [
            int(r["id"]) for r in active_rows[max_active:] if str(r["source"] or "") != "user_explicit"
        ]
        if overflow_ids:
            ph = ",".join("?" for _ in overflow_ids)
            await db.execute(
                f"UPDATE relationship_policies SET active = 0, updated_at = datetime('now') WHERE id IN ({ph})",
                overflow_ids,
            )

    # GC paused auto_inferred policies strictly within target_pid
    paused_auto = await (
        await db.execute(
            """
            SELECT id FROM relationship_policies
            WHERE persona_id = ? AND active = 0 AND source = 'auto_inferred'
            ORDER BY updated_at DESC, id DESC
            """,
            (target_pid,),
        )
    ).fetchall()
    if len(paused_auto) > max_paused_auto:
        prune_ids = [int(r["id"]) for r in paused_auto[max_paused_auto:]]
        ph = ",".join("?" for _ in prune_ids)
        await db.execute(f"DELETE FROM relationship_policies WHERE id IN ({ph})", prune_ids)

    await db.commit()
    return count


__all__ = ["VALID_POLICY_CATEGORIES", "apply_inferred_policies"]
