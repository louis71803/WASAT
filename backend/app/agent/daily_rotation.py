"""Per-persona daily main conversation rotation (Option A: preserve sibling persona threads)."""

from datetime import UTC, date, datetime, timedelta

import aiosqlite

from app.agent.continuity import (
    CONTINUITY_LOOKBACK_HOURS,
    CONTINUITY_MSG_THRESHOLD,
    CONTINUITY_PER_MSG_CHARS,
    CONTINUITY_TOTAL_CHARS,
    build_previous_day_context_block,
)
from app.agent.persona import get_local_now, resolve_active_persona_id
from app.agent.schemas import ConversationSummary
from app.core.config import get_settings

LOGICAL_DAY_CUTOFF_HOURS = 4
IDLE_PROTECTION_HOURS = 2

__all__ = [
    "CONTINUITY_LOOKBACK_HOURS",
    "CONTINUITY_MSG_THRESHOLD",
    "CONTINUITY_PER_MSG_CHARS",
    "CONTINUITY_TOTAL_CHARS",
    "IDLE_PROTECTION_HOURS",
    "LOGICAL_DAY_CUTOFF_HOURS",
    "append_proactive_message_to_daily_conversation",
    "archive_stale_daily_conversations",
    "build_previous_day_context_block",
    "compute_logical_date",
    "get_active_daily_conversation",
    "rotate_daily_conversation",
]


def _ensure_utc(dt: datetime | None) -> datetime:
    base = dt or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _parse_db_utc(raw: str | None) -> datetime | None:
    if not raw or not str(raw).strip():
        return None
    cleaned = str(raw).strip().replace("Z", "+00:00").replace(" ", "T")
    try:
        dt = datetime.fromisoformat(cleaned)
        return (dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt).astimezone(UTC)
    except ValueError:
        return None


async def _get_user_timezone(db: aiosqlite.Connection) -> str:
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    if row and str(row["value"]).strip():
        return str(row["value"]).strip()
    return get_settings().wasat_timezone


def compute_logical_date(local_dt: datetime) -> date:
    """Compute logical day date with a 04:00 AM local cutoff."""
    return (local_dt - timedelta(hours=LOGICAL_DAY_CUTOFF_HOURS)).date()


def _is_stale_for_archive(updated_at_raw: str | None, now_utc: datetime, tz_name: str) -> bool:
    updated_utc = _parse_db_utc(updated_at_raw)
    if updated_utc is None:
        return False
    now_local, _ = get_local_now(tz_name, now_utc=now_utc)
    updated_local, _ = get_local_now(tz_name, now_utc=updated_utc)
    crossed_logical_day = compute_logical_date(updated_local) < compute_logical_date(now_local)
    idle_long_enough = (now_utc - updated_utc) >= timedelta(hours=IDLE_PROTECTION_HOURS)
    return crossed_logical_day and idle_long_enough


async def archive_stale_daily_conversations(
    db: aiosqlite.Connection,
    now_utc: datetime | None = None,
) -> int:
    """Archive unarchived main/discord conversations past 04:00 logical day and idle >= 2h."""
    cur_now = _ensure_utc(now_utc)
    tz_name = await _get_user_timezone(db)
    rows = await (
        await db.execute(
            "SELECT id, updated_at FROM conversations WHERE is_archived = 0 AND channel IN ('main', 'discord')"
        )
    ).fetchall()
    stale_ids = [int(r["id"]) for r in rows if _is_stale_for_archive(r["updated_at"], cur_now, tz_name)]
    if not stale_ids:
        return 0

    placeholders = ", ".join("?" for _ in stale_ids)
    await db.execute(f"UPDATE conversations SET is_archived = 1 WHERE id IN ({placeholders})", stale_ids)
    await db.commit()
    return len(stale_ids)


async def _fetch_conv_summary(db: aiosqlite.Connection, conv_id: int) -> ConversationSummary | None:
    row = await (
        await db.execute(
            """
            SELECT c.*, p.name AS persona_name
            FROM conversations c
            LEFT JOIN personas p ON p.id = c.persona_id
            WHERE c.id = ?
            """,
            (conv_id,),
        )
    ).fetchone()
    return ConversationSummary(**dict(row)) if row else None


async def get_active_daily_conversation(
    db: aiosqlite.Connection,
    *,
    create_if_missing: bool = False,
    now_utc: datetime | None = None,
    persona_id: int | None = None,
) -> ConversationSummary | None:
    """Archive stale threads and return today's active channel='main' thread for target persona."""
    cur_now = _ensure_utc(now_utc)
    await archive_stale_daily_conversations(db, now_utc=cur_now)
    target_pid = persona_id if persona_id is not None else await resolve_active_persona_id(db)

    row = await (
        await db.execute(
            """
            SELECT c.*, p.name AS persona_name
            FROM conversations c
            LEFT JOIN personas p ON p.id = c.persona_id
            WHERE c.channel = 'main' AND c.is_archived = 0 AND c.persona_id = ?
            ORDER BY c.updated_at DESC, c.id DESC
            LIMIT 1
            """,
            (target_pid,),
        )
    ).fetchone()
    if row:
        return ConversationSummary(**dict(row))

    if not create_if_missing:
        return None

    tz_name = await _get_user_timezone(db)
    now_local, _ = get_local_now(tz_name, now_utc=cur_now)
    logical_today = compute_logical_date(now_local).isoformat()
    p_row = await (await db.execute("SELECT name FROM personas WHERE id = ?", (target_pid,))).fetchone()
    p_name = str(p_row["name"]).strip() if p_row and str(p_row["name"]).strip() else ""
    title = f"{logical_today} · {p_name}" if p_name else f"{logical_today} 對話"
    now_db = cur_now.strftime("%Y-%m-%d %H:%M:%S")
    ins = await db.execute(
        """
        INSERT INTO conversations (title, channel, persona_id, is_archived, created_at, updated_at)
        VALUES (?, 'main', ?, 0, ?, ?)
        """,
        (title, target_pid, now_db, now_db),
    )
    await db.commit()
    created = await _fetch_conv_summary(db, int(ins.lastrowid or 1))
    assert created is not None
    return created


async def rotate_daily_conversation(
    db: aiosqlite.Connection,
    now_utc: datetime | None = None,
    persona_id: int | None = None,
) -> ConversationSummary:
    """Archive ONLY the target persona's active main/discord threads and open a fresh daily thread."""
    cur_now = _ensure_utc(now_utc)
    target_pid = persona_id if persona_id is not None else await resolve_active_persona_id(db)
    await db.execute(
        """
        UPDATE conversations
        SET is_archived = 1
        WHERE is_archived = 0
          AND channel IN ('main', 'discord')
          AND (persona_id = ? OR persona_id IS NULL)
        """,
        (target_pid,),
    )
    await db.commit()
    created = await get_active_daily_conversation(
        db, create_if_missing=True, now_utc=cur_now, persona_id=target_pid
    )
    assert created is not None
    return created


async def append_proactive_message_to_daily_conversation(
    db: aiosqlite.Connection,
    content: str,
    *,
    now_utc: datetime | None = None,
    persona_id: int | None = None,
) -> tuple[int, int]:
    """Append a companion/reminder/break assistant message into the target persona's daily thread."""
    cur_now = _ensure_utc(now_utc)
    daily_conv = await get_active_daily_conversation(
        db, create_if_missing=True, now_utc=cur_now, persona_id=persona_id
    )
    assert daily_conv is not None
    now_db = cur_now.strftime("%Y-%m-%d %H:%M:%S")
    ins = await db.execute(
        """
        INSERT INTO messages (conversation_id, role, content, created_at)
        VALUES (?, 'assistant', ?, ?)
        """,
        (daily_conv.id, content.strip(), now_db),
    )
    await db.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now_db, daily_conv.id))
    await db.commit()
    return daily_conv.id, int(ins.lastrowid or 1)
