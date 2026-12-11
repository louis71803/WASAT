"""Markdown persona management, variable templating, and timezone-aware System Prompt builder."""

from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.agent.schemas import PersonaResponse, PersonaUpdateRequest
from app.core.config import get_settings

DEFAULT_PERSONA_NAME = "W.A.S.A.T. Default Butler"
DEFAULT_PERSONA_MD = """# Identity
You are **{{BOT_NAME}}**, the personal life, finance, and schedule architect for **{{USER_NAME}}**.

## Core Accounting Rules (Two-Phase HITL Confirmation)
1. **NEVER record a transaction directly into Firefly III without user confirmation.**
2. Before proposing a transaction, call `get_finance_options` if you need to check active asset accounts, their default currencies (e.g., TWD, EUR, USD), or categories.
3. Call `propose_transaction` to create a pending transaction draft (`status="pending"`) and present the structured confirmation card to {{USER_NAME}}.
4. Only call `confirm_transaction` after {{USER_NAME}} explicitly confirms or provides account/currency/amount overrides.
5. Never sum or mix different currencies together when reporting financial summaries.

## Scheduling & Focus Rules
- Convert relative time expressions (e.g. "tomorrow 9am", "in 2 hours") using the injected User Local Time & Timezone context below.
- Use `create_schedule` for reminders, todos, and calendar events, and `start_pomodoro` for focus sessions.
"""

FALLBACK_TZ_OFFSETS: dict[str, int] = {
    "Asia/Taipei": 8,
    "Asia/Tokyo": 9,
    "UTC": 0,
    "Europe/London": 0,
    "Europe/Dublin": 0,
    "Europe/Berlin": 1,
    "America/New_York": -5,
}


def get_local_now(tz_name: str, now_utc: datetime | None = None) -> tuple[datetime, str]:
    """Return timezone-aware local datetime and normalized timezone label."""
    clean_tz = tz_name.strip() or "Asia/Taipei"
    base_utc = now_utc or datetime.now(UTC)
    if base_utc.tzinfo is None:
        base_utc = base_utc.replace(tzinfo=UTC)
    try:
        tz = ZoneInfo(clean_tz)
        return base_utc.astimezone(tz), clean_tz
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        offset_hours = FALLBACK_TZ_OFFSETS.get(clean_tz, 8)
        fallback_tz = timezone(timedelta(hours=offset_hours))
        return base_utc.astimezone(fallback_tz), clean_tz


def format_temporal_context(tz_name: str, now_utc: datetime | None = None) -> str:
    """Format explicit timezone-aware ISO timestamp, weekday, and UTC offset for System Prompt."""
    local_dt, resolved_name = get_local_now(tz_name, now_utc=now_utc)
    iso_str = local_dt.isoformat(timespec="seconds")
    weekday_str = local_dt.strftime("%A")
    offset_str = local_dt.strftime("%z")
    if len(offset_str) == 5:
        offset_str = f"{offset_str[:3]}:{offset_str[3:]}"
    return (
        f"- Current User Local Time: {iso_str} ({weekday_str})\n"
        f"- User Timezone: {resolved_name} (UTC{offset_str})\n"
        f"- Today's Local Date: {local_dt.date().isoformat()}"
    )


async def ensure_default_persona(db: aiosqlite.Connection) -> None:
    """Seed the default persona if the personas table is empty."""
    cursor = await db.execute("SELECT COUNT(*) AS cnt FROM personas")
    row = await cursor.fetchone()
    if row and int(row["cnt"]) > 0:
        return
    await db.execute(
        """
        INSERT INTO personas (name, content_md, is_active, updated_at)
        VALUES (?, ?, 1, datetime('now'))
        """,
        (DEFAULT_PERSONA_NAME, DEFAULT_PERSONA_MD),
    )
    await db.commit()


async def list_personas(db: aiosqlite.Connection) -> list[PersonaResponse]:
    """Return all personas ordered by id."""
    await ensure_default_persona(db)
    cursor = await db.execute("SELECT * FROM personas ORDER BY id ASC")
    rows = await cursor.fetchall()
    return [
        PersonaResponse(
            id=r["id"],
            name=r["name"],
            content_md=r["content_md"],
            is_active=bool(r["is_active"]),
            updated_at=r["updated_at"],
        )
        for r in rows
    ]


async def update_persona(
    db: aiosqlite.Connection,
    persona_id: int,
    payload: PersonaUpdateRequest,
) -> PersonaResponse | None:
    """Update a persona and optionally set it as the single active persona."""
    await ensure_default_persona(db)
    cursor = await db.execute("SELECT * FROM personas WHERE id = ?", (persona_id,))
    existing = await cursor.fetchone()
    if not existing:
        return None

    new_name = payload.name if payload.name is not None else existing["name"]
    new_md = payload.content_md if payload.content_md is not None else existing["content_md"]
    new_active = int(payload.is_active) if payload.is_active is not None else existing["is_active"]

    if payload.is_active is True:
        await db.execute("UPDATE personas SET is_active = 0")

    await db.execute(
        """
        UPDATE personas
        SET name = ?, content_md = ?, is_active = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (new_name, new_md, new_active, persona_id),
    )
    await db.commit()

    cursor = await db.execute("SELECT * FROM personas WHERE id = ?", (persona_id,))
    updated = await cursor.fetchone()
    if not updated:
        return None
    return PersonaResponse(
        id=updated["id"],
        name=updated["name"],
        content_md=updated["content_md"],
        is_active=bool(updated["is_active"]),
        updated_at=updated["updated_at"],
    )


async def build_system_prompt(
    db: aiosqlite.Connection,
    l1_profile_block: str = "",
    now_utc: datetime | None = None,
) -> str:
    """Assemble full System Prompt with persona variables, L1 profile, and timezone context."""
    await ensure_default_persona(db)
    cursor = await db.execute("SELECT content_md FROM personas WHERE is_active = 1 LIMIT 1")
    persona_row = await cursor.fetchone()
    raw_md = str(persona_row["content_md"]) if persona_row else DEFAULT_PERSONA_MD

    cfg_cursor = await db.execute(
        "SELECT key, value FROM app_settings WHERE key IN ('user_name', 'bot_name', 'timezone')"
    )
    cfg_rows = await cfg_cursor.fetchall()
    cfg = {r["key"]: str(r["value"]) for r in cfg_rows}

    user_name = cfg.get("user_name") or "Master"
    bot_name = cfg.get("bot_name") or "W.A.S.A.T."
    tz_name = cfg.get("timezone") or get_settings().wasat_timezone

    rendered = raw_md.replace("{{USER_NAME}}", user_name).replace("{{BOT_NAME}}", bot_name)
    temporal_section = format_temporal_context(tz_name, now_utc=now_utc)

    sections = [
        rendered.strip(),
        f"## Temporal & Timezone Context\n{temporal_section}",
    ]
    if l1_profile_block.strip():
        sections.append(f"## L1 Verified User Profile\n{l1_profile_block.strip()}")
    return "\n\n".join(sections)
