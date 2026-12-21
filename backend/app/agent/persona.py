"""Markdown persona CRUD, timezone formatting, and System Prompt assembly."""

from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.agent.context_blocks import (
    DEFAULT_PERSONA_MD,
    DEFAULT_PERSONA_NAME,
    FALLBACK_TZ_OFFSETS,
    MULTI_BUBBLE_PACING_MD,
    TEMPORAL_GUARDRAILS_MD,
    build_firefly_context_block,
    build_five_layer_memory_sections,
    build_realtime_status_block,
)
from app.agent.schemas import (
    PersonaCreateRequest,
    PersonaResponse,
    PersonaUpdateRequest,
)
from app.core.config import get_settings
from app.finance.service import get_finance_options

__all__ = [
    "DEFAULT_PERSONA_MD", "DEFAULT_PERSONA_NAME", "FALLBACK_TZ_OFFSETS",
    "build_system_prompt", "create_persona", "delete_persona", "ensure_default_persona",
    "format_temporal_context", "get_finance_options", "get_local_now",
    "list_personas", "update_persona",
]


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
    """Seed the default persona if the personas table is empty."""
    row = await (await db.execute("SELECT COUNT(*) AS cnt FROM personas")).fetchone()
    if row and int(row["cnt"]) > 0:
        return
    await db.execute(
        "INSERT INTO personas (name, content_md, is_active, updated_at) VALUES (?, ?, 1, datetime('now'))",
        (DEFAULT_PERSONA_NAME, DEFAULT_PERSONA_MD),
    )
    await db.commit()


def _row_to_persona(row: aiosqlite.Row) -> PersonaResponse:
    return PersonaResponse(
        id=row["id"],
        name=row["name"],
        content_md=row["content_md"],
        is_active=bool(row["is_active"]),
        updated_at=row["updated_at"],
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
        "INSERT INTO personas (name, content_md, is_active, updated_at) VALUES (?, ?, ?, datetime('now'))",
        (payload.name.strip(), payload.content_md, 1 if payload.is_active else 0),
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
    new_name = payload.name.strip() if payload.name is not None else existing["name"]
    new_md = payload.content_md if payload.content_md is not None else existing["content_md"]
    new_active = int(payload.is_active) if payload.is_active is not None else existing["is_active"]
    if payload.is_active is True:
        await db.execute("UPDATE personas SET is_active = 0")
    await db.execute(
        "UPDATE personas SET name = ?, content_md = ?, is_active = ?, updated_at = datetime('now') WHERE id = ?",
        (new_name, new_md, new_active, persona_id),
    )
    await db.commit()
    updated = await (await db.execute("SELECT * FROM personas WHERE id = ?", (persona_id,))).fetchone()
    return _row_to_persona(updated) if updated else None


async def delete_persona(db: aiosqlite.Connection, persona_id: int) -> bool:
    """Delete a persona; raises ValueError if attempting to delete the last remaining persona."""
    await ensure_default_persona(db)
    cnt_row = await (await db.execute("SELECT COUNT(*) AS cnt FROM personas")).fetchone()
    target = await (await db.execute("SELECT id, is_active FROM personas WHERE id = ?", (persona_id,))).fetchone()
    if not target:
        return False
    if (int(cnt_row["cnt"]) if cnt_row else 0) <= 1:
        raise ValueError("Cannot delete the last remaining persona.")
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
) -> str:
    """Assemble full System Prompt with persona, timezone, Firefly, 5-layer memory, and live status."""
    await ensure_default_persona(db)
    persona_row = await (await db.execute("SELECT content_md FROM personas WHERE is_active = 1 LIMIT 1")).fetchone()
    raw_md = str(persona_row["content_md"]) if persona_row else DEFAULT_PERSONA_MD

    cfg_rows = await (
        await db.execute(
            "SELECT key, value FROM app_settings "
            "WHERE key IN ('user_name', 'bot_name', 'timezone', 'chat_bubble_split_enabled')"
        )
    ).fetchall()
    cfg = {r["key"]: str(r["value"]) for r in cfg_rows}
    user_name = cfg.get("user_name") or "Master"
    bot_name = cfg.get("bot_name") or "W.A.S.A.T."
    tz_name = cfg.get("timezone") or get_settings().wasat_timezone
    bubble_split_on = cfg.get("chat_bubble_split_enabled", "true").strip().lower() not in ("0", "false", "no", "off")

    rendered = raw_md.replace("{{USER_NAME}}", user_name).replace("{{BOT_NAME}}", bot_name)
    temporal_section = format_temporal_context(tz_name, now_utc=now_utc)
    if is_first_conversation:
        temporal_section += "\n- First Conversation: true (Remind once about Persona Editor)"
    temporal_section += TEMPORAL_GUARDRAILS_MD

    sections = [rendered.strip(), f"## Temporal & Timezone Context\n{temporal_section}"]
    if bubble_split_on:
        sections.append(MULTI_BUBBLE_PACING_MD)
    if include_firefly_context:
        firefly_line = await build_firefly_context_block(db, options_fetcher=get_finance_options)
        if firefly_line:
            sections.append(f"## Active Firefly Accounts & Currencies\n{firefly_line}")
    if l1_profile_block.strip():
        sections.append(f"## L1 Verified User Profile\n{l1_profile_block.strip()}")
    sections.extend(await build_five_layer_memory_sections(db))
    if previous_context_block.strip():
        sections.append(previous_context_block.strip())
    if recalled_memory_block.strip():
        sections.append(recalled_memory_block.strip())
    if tone_hint.strip():
        sections.append(f"## Turn Guidance\n{tone_hint.strip()}")
    sections.append(await build_realtime_status_block(db, now_utc=now_utc))
    return "\n\n".join(sections)
