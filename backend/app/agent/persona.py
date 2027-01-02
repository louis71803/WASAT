"""Markdown persona CRUD, timezone formatting, and System Prompt assembly."""

from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.agent.context_blocks import (
    ANTI_SLOP_STYLE_MD,
    CORE_TOOL_SAFETY_GUARD_MD,
    DEFAULT_PERSONA_MD,
    DEFAULT_PERSONA_NAME,
    FALLBACK_TZ_OFFSETS,
    MULTI_BUBBLE_PACING_MD,
    TEMPORAL_GUARDRAILS_MD,
    build_firefly_context_block,
    build_five_layer_memory_sections,
    build_realtime_status_block,
)
from app.agent.persona_presets import seed_official_twins_if_empty
from app.agent.schemas import (
    PersonaCreateRequest,
    PersonaResponse,
    PersonaUpdateRequest,
)
from app.core.config import get_settings
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.finance.service import get_finance_options

__all__ = [
    "DEFAULT_PERSONA_MD", "DEFAULT_PERSONA_NAME", "FALLBACK_TZ_OFFSETS",
    "build_system_prompt", "create_persona", "delete_persona", "ensure_default_persona",
    "format_temporal_context", "get_active_persona_row", "get_finance_options",
    "get_local_now", "list_personas", "resolve_active_persona_id", "update_persona",
]


def _normalize_avatar_pack_id(raw: str | None) -> str | None:
    cleaned = (raw or "").strip()
    return cleaned or None


def get_local_now(tz_name: str, now_utc: datetime | None = None) -> tuple[datetime, str]:
    """Return timezone-aware local datetime and normalized timezone label."""
    clean_tz = tz_name.strip() or "Asia/Taipei"
    base_utc = now_utc or datetime.now(UTC)
    if base_utc.tzinfo is None:
        base_utc = base_utc.replace(tzinfo=UTC)
    try:
        return base_utc.astimezone(ZoneInfo(clean_tz)), clean_tz
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        fallback_tz = timezone(timedelta(hours=FALLBACK_TZ_OFFSETS.get(clean_tz, 8)))
        return base_utc.astimezone(fallback_tz), clean_tz


def format_temporal_context(tz_name: str, now_utc: datetime | None = None) -> str:
    """Format explicit timezone-aware ISO timestamp, weekday, and UTC offset for System Prompt."""
    local_dt, resolved_name = get_local_now(tz_name, now_utc=now_utc)
    offset_str = local_dt.strftime("%z")
    if len(offset_str) == 5:
        offset_str = f"{offset_str[:3]}:{offset_str[3:]}"
    return (
        f"- Current User Local Time: {local_dt.isoformat(timespec='seconds')} ({local_dt.strftime('%A')})\n"
        f"- User Timezone: {resolved_name} (UTC{offset_str})\n"
        f"- Today's Local Date: {local_dt.date().isoformat()}"
    )


async def ensure_default_persona(db: aiosqlite.Connection) -> None:
    """Seed official Castor & Pollux personas when the personas table is empty."""
    await seed_official_twins_if_empty(db)


async def get_active_persona_row(db: aiosqlite.Connection) -> dict[str, Any] | None:
    """Return the active persona row as a dict (id, name, content_md, avatar_pack_id), or None if unseeded."""
    row = await (
        await db.execute(
            "SELECT id, name, content_md, avatar_pack_id FROM personas WHERE is_active = 1 ORDER BY id ASC LIMIT 1"
        )
    ).fetchone()
    if not row:
        row = await (
            await db.execute(
                "SELECT id, name, content_md, avatar_pack_id FROM personas ORDER BY id ASC LIMIT 1"
            )
        ).fetchone()
    return dict(row) if row else None


async def resolve_active_persona_id(db: aiosqlite.Connection) -> int:
    """Return active persona ID (or oldest persona ID, or fallback 1 when table is empty)."""
    row = await get_active_persona_row(db)
    return int(row["id"]) if row else 1


def _row_to_persona(row: aiosqlite.Row) -> PersonaResponse:
    d = dict(row)
    return PersonaResponse(
        id=int(d["id"]),
        name=str(d["name"]),
        content_md=str(d["content_md"]),
        is_active=bool(d["is_active"]),
        avatar_pack_id=d.get("avatar_pack_id"),
        updated_at=str(d["updated_at"]),
    )


async def list_personas(db: aiosqlite.Connection) -> list[PersonaResponse]:
    """Return all personas ordered by id."""
    await ensure_default_persona(db)
    rows = await (await db.execute("SELECT * FROM personas ORDER BY id ASC")).fetchall()
    return [_row_to_persona(r) for r in rows]


async def create_persona(db: aiosqlite.Connection, payload: PersonaCreateRequest) -> PersonaResponse:
    """Create a custom persona and optionally activate it."""
    await ensure_default_persona(db)
    if payload.is_active:
        await db.execute("UPDATE personas SET is_active = 0")
    ins = await db.execute(
        "INSERT INTO personas (name, content_md, is_active, avatar_pack_id, updated_at) "
        "VALUES (?, ?, ?, ?, datetime('now'))",
        (
            payload.name.strip(),
            payload.content_md,
            1 if payload.is_active else 0,
            _normalize_avatar_pack_id(payload.avatar_pack_id),
        ),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM personas WHERE id = ?", (ins.lastrowid or 1,))).fetchone()
    assert row is not None
    return _row_to_persona(row)


async def update_persona(
    db: aiosqlite.Connection,
    persona_id: int,
    payload: PersonaUpdateRequest,
) -> PersonaResponse | None:
    """Update a persona and optionally set it as the single active persona."""
    await ensure_default_persona(db)
    existing = await (await db.execute("SELECT * FROM personas WHERE id = ?", (persona_id,))).fetchone()
    if not existing:
        return None
    ex = dict(existing)
    new_name = payload.name.strip() if payload.name is not None else ex["name"]
    new_md = payload.content_md if payload.content_md is not None else ex["content_md"]
    new_active = int(payload.is_active) if payload.is_active is not None else ex["is_active"]
    new_avatar = (
        _normalize_avatar_pack_id(payload.avatar_pack_id)
        if "avatar_pack_id" in payload.model_fields_set
        else ex.get("avatar_pack_id")
    )
    if payload.is_active is True:
        await db.execute("UPDATE personas SET is_active = 0")
    await db.execute(
        "UPDATE personas SET name = ?, content_md = ?, is_active = ?, avatar_pack_id = ?, "
        "updated_at = datetime('now') WHERE id = ?",
        (new_name, new_md, new_active, new_avatar, persona_id),
    )
    await db.commit()
    updated = await (await db.execute("SELECT * FROM personas WHERE id = ?", (persona_id,))).fetchone()
    return _row_to_persona(updated) if updated else None


async def delete_persona(db: aiosqlite.Connection, persona_id: int) -> bool:
    """Delete a persona, clean its policies/signals, archive its active threads, and promote fallback."""
    await ensure_default_persona(db)
    cnt_row = await (await db.execute("SELECT COUNT(*) AS cnt FROM personas")).fetchone()
    target = await (await db.execute("SELECT id, is_active FROM personas WHERE id = ?", (persona_id,))).fetchone()
    if not target:
        return False
    if (int(cnt_row["cnt"]) if cnt_row else 0) <= 1:
        raise ValueError("Cannot delete the last remaining persona.")

    await db.execute("DELETE FROM relationship_policies WHERE persona_id = ?", (persona_id,))
    await db.execute("DELETE FROM persona_runtime_state WHERE persona_id = ?", (persona_id,))
    await db.execute("DELETE FROM persona_lore_entries WHERE persona_id = ?", (persona_id,))
    await db.execute("UPDATE open_loops SET origin_persona_id = NULL WHERE origin_persona_id = ?", (persona_id,))
    await db.execute("UPDATE shared_topics SET persona_id = NULL WHERE persona_id = ?", (persona_id,))
    await db.execute("UPDATE interaction_signals SET persona_id = NULL WHERE persona_id = ?", (persona_id,))
    await db.execute("UPDATE annual_reviews SET persona_id = NULL WHERE persona_id = ?", (persona_id,))
    await db.execute("UPDATE monthly_reports SET persona_id = NULL WHERE persona_id = ?", (persona_id,))
    await db.execute("UPDATE weekly_reviews SET persona_id = NULL WHERE persona_id = ?", (persona_id,))
    await db.execute(
        "UPDATE conversations SET is_archived = 1 WHERE persona_id = ? AND is_archived = 0",
        (persona_id,),
    )
    await db.execute("UPDATE conversations SET persona_id = NULL WHERE persona_id = ?", (persona_id,))
    await db.execute("DELETE FROM personas WHERE id = ?", (persona_id,))
    if bool(target["is_active"]):
        next_row = await (await db.execute("SELECT id FROM personas ORDER BY id ASC LIMIT 1")).fetchone()
        if next_row:
            await db.execute(
                "UPDATE personas SET is_active = 1, updated_at = datetime('now') WHERE id = ?",
                (next_row["id"],),
            )
    await db.commit()
    return True


async def _resolve_prompt_persona(
    db: aiosqlite.Connection,
    persona_id: int | None,
    conversation_id: int | None,
) -> tuple[int, str]:
    """Resolve effective (persona_id, content_md), locking onto conversation's persona when continuing old threads."""
    await ensure_default_persona(db)
    candidate_pid = persona_id
    if candidate_pid is None and conversation_id is not None:
        c_row = await (
            await db.execute("SELECT persona_id FROM conversations WHERE id = ?", (conversation_id,))
        ).fetchone()
        if c_row and c_row["persona_id"] is not None:
            candidate_pid = int(c_row["persona_id"])
    if candidate_pid is not None:
        p_row = await (
            await db.execute("SELECT id, content_md FROM personas WHERE id = ?", (candidate_pid,))
        ).fetchone()
        if p_row:
            return int(p_row["id"]), str(p_row["content_md"])
    active = await get_active_persona_row(db)
    if active:
        return int(active["id"]), str(active["content_md"])
    return 1, DEFAULT_PERSONA_MD


async def build_system_prompt(
    db: aiosqlite.Connection,
    l1_profile_block: str = "",
    now_utc: datetime | None = None,
    is_first_conversation: bool = False,
    recalled_memory_block: str = "",
    previous_context_block: str = "",
    *,
    tone_hint: str = "",
    include_firefly_context: bool = True,
    persona_id: int | None = None,
    conversation_id: int | None = None,
    elapsed_gap_hint: str = "",
    living_context_block: str = "",
) -> str:
    """Assemble full System Prompt with persona, timezone, Firefly, 5-layer memory, and live status."""
    effective_pid, raw_md = await _resolve_prompt_persona(db, persona_id, conversation_id)

    cfg_rows = await (
        await db.execute(
            "SELECT key, value FROM app_settings "
            "WHERE key IN ('timezone', 'chat_bubble_split_enabled')"
        )
    ).fetchall()
    cfg = {r["key"]: str(r["value"]) for r in cfg_rows}
    user_name, bot_name = await load_persona_var_values(db)
    tz_name = cfg.get("timezone") or get_settings().wasat_timezone
    bubble_split_on = cfg.get("chat_bubble_split_enabled", "true").strip().lower() not in ("0", "false", "no", "off")

    rendered = render_persona_placeholders(raw_md, user_name=user_name, bot_name=bot_name)
    temporal_section = format_temporal_context(tz_name, now_utc=now_utc)
    if is_first_conversation:
        temporal_section += "\n- First Conversation: true (Remind once about Persona Editor)"
    temporal_section += TEMPORAL_GUARDRAILS_MD

    sections = [rendered.strip()]
    if "Core Accounting Rules (Max 2-Turn HITL Confirmation)" not in rendered:
        sections.append(
            render_persona_placeholders(CORE_TOOL_SAFETY_GUARD_MD, user_name=user_name, bot_name=bot_name)
        )
    sections.append(f"## Temporal & Timezone Context\n{temporal_section}")
    sections.append(ANTI_SLOP_STYLE_MD)
    if bubble_split_on:
        sections.append(MULTI_BUBBLE_PACING_MD)
    if include_firefly_context:
        firefly_line = await build_firefly_context_block(db, options_fetcher=get_finance_options)
        if firefly_line:
            sections.append(f"## Active Firefly Accounts & Currencies\n{firefly_line}")
    if l1_profile_block.strip():
        sections.append(f"## L1 Verified User Profile\n{l1_profile_block.strip()}")
    sections.extend(await build_five_layer_memory_sections(db, persona_id=effective_pid))
    if previous_context_block.strip():
        sections.append(previous_context_block.strip())
    if recalled_memory_block.strip():
        sections.append(recalled_memory_block.strip())
    if tone_hint.strip():
        sections.append(f"## Turn Guidance\n{tone_hint.strip()}")
    if living_context_block.strip():
        clean_living = living_context_block.strip()
        sections.append(clean_living if clean_living.startswith("## ") else f"## Living Companion Context\n{clean_living}")
    sections.append(await build_realtime_status_block(db, now_utc=now_utc, elapsed_gap_hint=elapsed_gap_hint))
    return "\n\n".join(sections)
