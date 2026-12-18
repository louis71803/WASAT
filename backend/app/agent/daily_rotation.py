"""Web & Discord shared daily main conversation rotation and previous-day continuity."""

from datetime import UTC, date, datetime, timedelta

import aiosqlite

from app.agent.bubbles import restore_bubble_separators_for_history
from app.agent.persona import get_local_now
from app.agent.schemas import ConversationSummary
from app.core.config import get_settings

LOGICAL_DAY_CUTOFF_HOURS = 4
IDLE_PROTECTION_HOURS = 2
CONTINUITY_MSG_THRESHOLD = 6
CONTINUITY_LOOKBACK_HOURS = 48
CONTINUITY_MAX_MESSAGES = 6
CONTINUITY_PER_MSG_CHARS = 150
CONTINUITY_TOTAL_CHARS = 900


def _ensure_utc(dt: datetime | None) -> datetime:
    base = dt or datetime.now(UTC)
    if base.tzinfo is None:
        return base.replace(tzinfo=UTC)
    return base.astimezone(UTC)


def _parse_db_utc(raw: str | None) -> datetime | None:
    if not raw or not str(raw).strip():
        return None
    cleaned = str(raw).strip().replace("Z", "+00:00").replace(" ", "T")
    try:
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except ValueError:
        return None


async def _get_user_timezone(db: aiosqlite.Connection) -> str:
    cur = await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
    row = await cur.fetchone()
    if row and str(row["value"]).strip():
        return str(row["value"]).strip()
    return get_settings().wasat_timezone


def compute_logical_date(local_dt: datetime) -> date:
    """Compute logical day date with a 04:00 AM local cutoff."""
    return (local_dt - timedelta(hours=LOGICAL_DAY_CUTOFF_HOURS)).date()


def _is_stale_for_archive(
    updated_at_raw: str | None,
    now_utc: datetime,
    tz_name: str,
) -> bool:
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
    cur = await db.execute(
        """
        SELECT id, updated_at
        FROM conversations
        WHERE is_archived = 0 AND channel IN ('main', 'discord')
        """
    )
    rows = await cur.fetchall()
    stale_ids = [int(r["id"]) for r in rows if _is_stale_for_archive(r["updated_at"], cur_now, tz_name)]
    if not stale_ids:
        return 0

    placeholders = ", ".join("?" for _ in stale_ids)
    await db.execute(
        f"UPDATE conversations SET is_archived = 1 WHERE id IN ({placeholders})",
        stale_ids,
    )
    await db.commit()
    return len(stale_ids)


async def get_active_daily_conversation(
    db: aiosqlite.Connection,
    *,
    create_if_missing: bool = False,
    now_utc: datetime | None = None,
) -> ConversationSummary | None:
    """Archive stale daily threads and return today's active shared channel='main' conversation."""
    cur_now = _ensure_utc(now_utc)
    await archive_stale_daily_conversations(db, now_utc=cur_now)

    cur = await db.execute(
        """
        SELECT * FROM conversations
        WHERE channel = 'main' AND is_archived = 0
        ORDER BY updated_at DESC, id DESC
        LIMIT 1
        """
    )
    row = await cur.fetchone()
    if row:
        return ConversationSummary(**dict(row))

    if not create_if_missing:
        return None

    tz_name = await _get_user_timezone(db)
    now_local, _ = get_local_now(tz_name, now_utc=cur_now)
    logical_today = compute_logical_date(now_local).isoformat()
    title = f"{logical_today} 對話"
    now_db = cur_now.strftime("%Y-%m-%d %H:%M:%S")
    ins = await db.execute(
        """
        INSERT INTO conversations (title, channel, is_archived, created_at, updated_at)
        VALUES (?, 'main', 0, ?, ?)
        """,
        (title, now_db, now_db),
    )
    await db.commit()
    new_id = int(ins.lastrowid or 1)
    created_cur = await db.execute("SELECT * FROM conversations WHERE id = ?", (new_id,))
    created_row = await created_cur.fetchone()
    assert created_row is not None
    return ConversationSummary(**dict(created_row))


async def rotate_daily_conversation(
    db: aiosqlite.Connection,
    now_utc: datetime | None = None,
) -> ConversationSummary:
    """Manually archive all active main/discord conversations and open a fresh shared main thread."""
    cur_now = _ensure_utc(now_utc)
    await db.execute(
        """
        UPDATE conversations
        SET is_archived = 1
        WHERE is_archived = 0 AND channel IN ('main', 'discord')
        """
    )
    await db.commit()
    created = await get_active_daily_conversation(db, create_if_missing=True, now_utc=cur_now)
    assert created is not None
    return created


async def build_previous_day_context_block(
    db: aiosqlite.Connection,
    current_conv_id: int,
    current_msg_count: int,
    now_utc: datetime | None = None,
) -> str:
    """Return read-only continuity snippet from recent archived conversation when thread is fresh (< 6 msgs)."""
    if current_msg_count >= CONTINUITY_MSG_THRESHOLD:
        return ""

    cur_now = _ensure_utc(now_utc)
    tz_name = await _get_user_timezone(db)
    cutoff_utc = cur_now - timedelta(hours=CONTINUITY_LOOKBACK_HOURS)

    conv_cur = await db.execute(
        """
        SELECT id, updated_at FROM conversations
        WHERE is_archived = 1
          AND id != ?
          AND channel IN ('main', 'discord', 'web')
        ORDER BY updated_at DESC, id DESC
        LIMIT 10
        """,
        (current_conv_id,),
    )
    prev_conv_id: int | None = None
    for row in await conv_cur.fetchall():
        upd_dt = _parse_db_utc(row["updated_at"])
        if upd_dt is not None and upd_dt >= cutoff_utc:
            cnt_cur = await db.execute(
                """
                SELECT COUNT(*) AS cnt FROM messages
                WHERE conversation_id = ?
                  AND role IN ('user', 'assistant')
                  AND TRIM(COALESCE(content, '')) != ''
                """,
                (int(row["id"]),),
            )
            cnt_row = await cnt_cur.fetchone()
            if cnt_row and int(cnt_row["cnt"]) > 0:
                prev_conv_id = int(row["id"])
                break

    if prev_conv_id is None:
        return ""

    msg_cur = await db.execute(
        """
        SELECT role, content, created_at FROM messages
        WHERE conversation_id = ?
          AND role IN ('user', 'assistant')
          AND TRIM(COALESCE(content, '')) != ''
        ORDER BY id DESC
        LIMIT ?
        """,
        (prev_conv_id, CONTINUITY_MAX_MESSAGES),
    )
    rows = list(reversed(await msg_cur.fetchall()))
    if not rows:
        return ""

    lines: list[str] = [
        "## Previous Conversation Continuity (Yesterday / Recent)",
        "Read-only snippet from the most recent archived thread so you remember ongoing context naturally (do not repeat timestamps):",
    ]
    used_chars = sum(len(ln) + 1 for ln in lines)

    for r in rows:
        role_label = "User" if str(r["role"]) == "user" else "Assistant"
        cleaned = restore_bubble_separators_for_history(str(r["content"] or "")).replace("\n", " ").strip()
        if not cleaned:
            continue
        if len(cleaned) > CONTINUITY_PER_MSG_CHARS:
            cleaned = cleaned[: CONTINUITY_PER_MSG_CHARS - 1] + "…"
        dt_utc = _parse_db_utc(r["created_at"])
        ts_prefix = ""
        if dt_utc is not None:
            local_dt, _ = get_local_now(tz_name, now_utc=dt_utc)
            ts_prefix = f"[{local_dt.strftime('%m/%d %H:%M')}] "
        entry = f"- {ts_prefix}{role_label}: {cleaned}"
        if used_chars + len(entry) + 1 > CONTINUITY_TOTAL_CHARS:
            break
        lines.append(entry)
        used_chars += len(entry) + 1

    return "\n".join(lines) if len(lines) > 2 else ""


async def append_proactive_message_to_daily_conversation(
    db: aiosqlite.Connection,
    content: str,
    *,
    now_utc: datetime | None = None,
) -> tuple[int, int]:
    """Append a companion/reminder/break assistant message into today's shared channel='main' thread."""
    cur_now = _ensure_utc(now_utc)
    daily_conv = await get_active_daily_conversation(db, create_if_missing=True, now_utc=cur_now)
    assert daily_conv is not None
    now_db = cur_now.strftime("%Y-%m-%d %H:%M:%S")
    ins = await db.execute(
        """
        INSERT INTO messages (conversation_id, role, content, created_at)
        VALUES (?, 'assistant', ?, ?)
        """,
        (daily_conv.id, content.strip(), now_db),
    )
    await db.execute(
        "UPDATE conversations SET updated_at = ? WHERE id = ?",
        (now_db, daily_conv.id),
    )
    await db.commit()
    return daily_conv.id, int(ins.lastrowid or 1)
