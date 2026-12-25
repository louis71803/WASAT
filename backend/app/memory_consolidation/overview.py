"""Read-only overview queries and checkpoint settings for L4 memory consolidation."""

import json
from typing import Any

import aiosqlite

from app.agent.persona import resolve_active_persona_id
from app.core.config import get_settings
from app.memory_consolidation.schemas import (
    MemoryBriefItem,
    MemoryOverviewResponse,
    PersonEntityItem,
    RelationshipPolicyItem,
)


async def load_consolidation_config(db: aiosqlite.Connection) -> dict[str, Any]:
    """Read consolidation runtime settings from app_settings with safe defaults."""
    rows = await (
        await db.execute(
            """
            SELECT key, value FROM app_settings
            WHERE key IN (
                'consolidation_enabled', 'consolidation_auto_digest_enabled',
                'consolidation_last_run_at', 'consolidation_watermark_msg_id',
                'consolidation_diary_updated_at', 'consolidation_cooldown_hours',
                'consolidation_min_new_messages', 'worker_provider_id', 'timezone'
            )
            """
        )
    ).fetchall()
    cfg = {str(r["key"]): str(r["value"]) for r in rows}

    def _as_int(key: str, default: int) -> int:
        raw = (cfg.get(key) or "").strip()
        try:
            return int(raw)
        except ValueError:
            return default

    raw_worker = (cfg.get("worker_provider_id") or "").strip()
    auto_digest_raw = cfg.get("consolidation_auto_digest_enabled", "false").strip().lower()
    return {
        "enabled": cfg.get("consolidation_enabled", "true").strip().lower() not in ("0", "false", "no", "off"),
        "auto_digest_enabled": auto_digest_raw in ("1", "true", "yes", "on"),
        "last_run_at": (cfg.get("consolidation_last_run_at") or "").strip() or None,
        "watermark_message_id": max(0, _as_int("consolidation_watermark_msg_id", 0)),
        "diary_updated_at": (cfg.get("consolidation_diary_updated_at") or "").strip(),
        "cooldown_hours": max(0, _as_int("consolidation_cooldown_hours", 4)),
        "min_new_messages": max(1, _as_int("consolidation_min_new_messages", 15)),
        "worker_provider_id": int(raw_worker) if raw_worker.isdigit() else None,
        "timezone": (cfg.get("timezone") or "").strip() or get_settings().wasat_timezone,
    }


async def update_consolidation_config(
    db: aiosqlite.Connection,
    *,
    enabled: bool | None = None,
    auto_digest_enabled: bool | None = None,
) -> dict[str, Any]:
    """Persist consolidation toggles (enabled / auto_digest_enabled) into app_settings."""
    pairs: list[tuple[str, str]] = []
    if enabled is not None:
        pairs.append(("consolidation_enabled", "true" if enabled else "false"))
    if auto_digest_enabled is not None:
        pairs.append(("consolidation_auto_digest_enabled", "true" if auto_digest_enabled else "false"))
    for key, val in pairs:
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret, updated_at)
            VALUES (?, ?, 0, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
            """,
            (key, val),
        )
    if pairs:
        await db.commit()
    return await load_consolidation_config(db)


async def save_consolidation_checkpoint(
    db: aiosqlite.Connection,
    *,
    watermark_msg_id: int,
    last_run_at_iso: str,
    diary_updated_at: str | None = None,
) -> None:
    """Persist watermark message ID, diary updated_at watermark, and last_run_at timestamp."""
    pairs: list[tuple[str, str]] = [
        ("consolidation_watermark_msg_id", str(watermark_msg_id)),
        ("consolidation_last_run_at", last_run_at_iso),
    ]
    if diary_updated_at is not None:
        pairs.append(("consolidation_diary_updated_at", diary_updated_at))
    for key, val in pairs:
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret, updated_at)
            VALUES (?, ?, 0, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
            """,
            (key, val),
        )
    await db.commit()


async def get_memory_overview(
    db: aiosqlite.Connection,
    *,
    persona_id: int | None = None,
) -> MemoryOverviewResponse:
    """Load latest Layer-3 brief, Layer-4 people, and persona-scoped Layer-5 active policies."""
    target_pid = persona_id if persona_id is not None else await resolve_active_persona_id(db)
    p_name_row = await (
        await db.execute("SELECT name FROM personas WHERE id = ?", (target_pid,))
    ).fetchone()
    persona_name = str(p_name_row["name"]) if p_name_row else None

    b_row = await (await db.execute("SELECT * FROM memory_briefs ORDER BY id DESC LIMIT 1")).fetchone()
    latest_brief = (
        MemoryBriefItem(
            id=int(b_row["id"]),
            brief_md=str(b_row["brief_md"]),
            watermark_message_id=int(b_row["watermark_message_id"]),
            signals_processed=int(b_row["signals_processed"]),
            created_at=str(b_row["created_at"]),
        )
        if b_row
        else None
    )

    p_rows = await (
        await db.execute("SELECT * FROM people_entities ORDER BY updated_at DESC, id DESC LIMIT 50")
    ).fetchall()
    people: list[PersonEntityItem] = []
    for r in p_rows:
        try:
            aliases = json.loads(str(r["aliases_json"] or "[]"))
            if not isinstance(aliases, list):
                aliases = []
        except (json.JSONDecodeError, TypeError):
            aliases = []
        people.append(
            PersonEntityItem(
                id=int(r["id"]),
                name=str(r["name"]),
                aliases=[str(a) for a in aliases],
                relationship=str(r["relationship"] or ""),
                summary=str(r["summary"] or ""),
                notes=str(r["notes"] or ""),
                source=str(r["source"] or "auto_inferred"),
                updated_at=str(r["updated_at"]),
            )
        )

    pol_rows = await (
        await db.execute(
            """
            SELECT * FROM relationship_policies
            WHERE active = 1 AND persona_id = ?
            ORDER BY CASE WHEN source = 'user_explicit' THEN 0 ELSE 1 END,
                     confidence DESC, updated_at DESC
            LIMIT 20
            """,
            (target_pid,),
        )
    ).fetchall()
    policies = [
        RelationshipPolicyItem(
            id=int(r["id"]),
            persona_id=int(r["persona_id"]) if r["persona_id"] is not None else target_pid,
            policy_key=str(r["policy_key"]),
            category=str(r["category"] or "style"),
            instruction=str(r["instruction"]),
            source=str(r["source"] or "auto_inferred"),
            confidence=float(r["confidence"]) if r["confidence"] is not None else 0.7,
            active=bool(r["active"]),
            updated_at=str(r["updated_at"]),
        )
        for r in pol_rows
    ]
    return MemoryOverviewResponse(
        latest_brief=latest_brief,
        people=people,
        policies=policies,
        persona_id=target_pid,
        persona_name=persona_name,
    )
