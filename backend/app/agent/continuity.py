"""Same-persona previous-day continuity and cross-persona companion handoff context builder."""

from datetime import UTC, datetime, timedelta

import aiosqlite

from app.agent.bubbles import restore_bubble_separators_for_history
from app.agent.persona import get_local_now
from app.core.config import get_settings

CONTINUITY_MSG_THRESHOLD = 6
CONTINUITY_COMPACT_THRESHOLD = 16
CONTINUITY_COMPACT_MAX_CHARS = 120
CONTINUITY_LOOKBACK_HOURS = 48
HANDOFF_LOOKBACK_HOURS = 24
CONTINUITY_MAX_SAME = 4
CONTINUITY_MAX_HANDOFF = 4
CONTINUITY_PER_MSG_CHARS = 150
CONTINUITY_TOTAL_CHARS = 1100


def _ensure_utc(dt: datetime | None) -> datetime:
    base = dt or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _parse_db_utc(raw: str | None) -> datetime | None:
    if not raw or not str(raw).strip():
        return None
    try:
        dt = datetime.fromisoformat(str(raw).strip().replace("Z", "+00:00").replace(" ", "T"))
        return (dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt).astimezone(UTC)
    except ValueError:
        return None


async def _get_user_timezone(db: aiosqlite.Connection) -> str:
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    return str(row["value"]).strip() if row and str(row["value"]).strip() else get_settings().wasat_timezone


async def _resolve_current_persona_id(
    db: aiosqlite.Connection, current_conv_id: int, persona_id: int | None
) -> int | None:
    if persona_id is not None:
        return persona_id
    row = await (await db.execute("SELECT persona_id FROM conversations WHERE id = ?", (current_conv_id,))).fetchone()
    if row and row["persona_id"] is not None:
        return int(row["persona_id"])
    p_row = await (
        await db.execute("SELECT id FROM personas WHERE is_active = 1 ORDER BY id ASC LIMIT 1")
    ).fetchone()
    return int(p_row["id"]) if p_row else None


async def _find_recent_nonempty_conv(
    db: aiosqlite.Connection, rows: list[aiosqlite.Row], cutoff_utc: datetime
) -> aiosqlite.Row | None:
    for row in rows:
        upd_dt = _parse_db_utc(row["updated_at"])
        if upd_dt is None or upd_dt < cutoff_utc:
            continue
        cnt = await (
            await db.execute(
                "SELECT COUNT(*) AS cnt FROM messages WHERE conversation_id = ? "
                "AND role IN ('user', 'assistant') AND TRIM(COALESCE(content, '')) != ''",
                (int(row["id"]),),
            )
        ).fetchone()
        if cnt and int(cnt["cnt"]) > 0:
            return row
    return None


async def _fetch_tail_messages(db: aiosqlite.Connection, conv_id: int, limit: int) -> list[aiosqlite.Row]:
    cur = await db.execute(
        "SELECT role, content, created_at FROM messages WHERE conversation_id = ? "
        "AND role IN ('user', 'assistant') AND TRIM(COALESCE(content, '')) != '' ORDER BY id DESC LIMIT ?",
        (conv_id, limit),
    )
    return list(reversed(await cur.fetchall()))


def _format_section(
    header: list[str],
    rows: list[aiosqlite.Row],
    tz_name: str,
    *,
    user_label: str,
    assistant_label: str,
    budget: int,
) -> tuple[str | None, int]:
    used = sum(len(ln) + 1 for ln in header)
    entries: list[str] = []
    for r in rows:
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
        role_label = user_label if str(r["role"]) == "user" else assistant_label
        entry = f"- {ts_prefix}{role_label}: {cleaned}"
        if used + len(entry) + 1 > budget:
            break
        entries.append(entry)
        used += len(entry) + 1
    return ("\n".join([*header, *entries]), used) if entries else (None, 0)


def _format_compact_tail_memo(rows: list[aiosqlite.Row], max_chars: int = CONTINUITY_COMPACT_MAX_CHARS) -> str:
    """Build a concise <=120-char tail memo for mid-conversation turns (msgs 6..15)."""
    snippets: list[str] = []
    for r in reversed(rows):
        cleaned = restore_bubble_separators_for_history(str(r["content"] or "")).replace("\n", " ").strip()
        if not cleaned:
            continue
        role_tag = "U" if str(r["role"]) == "user" else "A"
        snippets.append(f"{role_tag}:{cleaned[:60]}")
        if len(snippets) >= 2:
            break
    if not snippets:
        return ""
    body = " / ".join(reversed(snippets))
    if len(body) > max_chars:
        body = body[: max(1, max_chars - 1)].rstrip() + "…"
    return f"## Previous Day Tail Memo (Compact, Read-Only)\n- {body}"


async def build_previous_day_context_block(
    db: aiosqlite.Connection,
    current_conv_id: int,
    current_msg_count: int,
    now_utc: datetime | None = None,
    persona_id: int | None = None,
) -> str:
    """Return full continuity (<6 msgs), compact <=120-char tail memo (6..15 msgs), or '' (>=16 msgs)."""
    if current_msg_count >= CONTINUITY_COMPACT_THRESHOLD:
        return ""

    cur_now = _ensure_utc(now_utc)
    tz_name = await _get_user_timezone(db)
    target_pid = await _resolve_current_persona_id(db, current_conv_id, persona_id)
    blocks: list[str] = []
    remaining = CONTINUITY_TOTAL_CHARS

    # Section 1: Same-persona archived thread within 48h
    if target_pid is not None:
        same_sql = (
            "SELECT id, updated_at FROM conversations WHERE is_archived = 1 AND id != ? "
            "AND channel IN ('main', 'discord', 'web') AND (persona_id = ? OR persona_id IS NULL) "
            "ORDER BY updated_at DESC, id DESC LIMIT 10"
        )
        same_rows = list(await (await db.execute(same_sql, (current_conv_id, target_pid))).fetchall())
    else:
        same_sql = (
            "SELECT id, updated_at FROM conversations WHERE is_archived = 1 AND id != ? "
            "AND channel IN ('main', 'discord', 'web') ORDER BY updated_at DESC, id DESC LIMIT 10"
        )
        same_rows = list(await (await db.execute(same_sql, (current_conv_id,))).fetchall())

    same_conv = await _find_recent_nonempty_conv(db, same_rows, cur_now - timedelta(hours=CONTINUITY_LOOKBACK_HOURS))
    if current_msg_count >= CONTINUITY_MSG_THRESHOLD:
        if same_conv is None:
            return ""
        tail = await _fetch_tail_messages(db, int(same_conv["id"]), 3)
        return _format_compact_tail_memo(tail, max_chars=CONTINUITY_COMPACT_MAX_CHARS)

    if same_conv is not None:
        tail = await _fetch_tail_messages(db, int(same_conv["id"]), CONTINUITY_MAX_SAME)
        sec, used = _format_section(
            [
                "## Previous Conversation Continuity (Yesterday / Recent)",
                "Read-only snippet from the most recent archived thread so you remember ongoing context naturally (do not repeat timestamps):",
            ],
            tail, tz_name, user_label="User", assistant_label="Assistant", budget=remaining,
        )
        if sec:
            blocks.append(sec)
            remaining = max(0, remaining - used - 2)

    # Section 2: Cross-persona companion handoff (including unarchived today threads within 24h)
    if target_pid is not None and remaining > 120:
        other_rows = list(
            await (
                await db.execute(
                    """
                    SELECT c.id, c.updated_at, c.persona_id, COALESCE(p.name, '另一位夥伴') AS persona_name
                    FROM conversations c LEFT JOIN personas p ON p.id = c.persona_id
                    WHERE c.id != ? AND c.persona_id IS NOT NULL AND c.persona_id != ?
                      AND c.channel IN ('main', 'discord', 'web')
                    ORDER BY c.updated_at DESC, c.id DESC LIMIT 10
                    """,
                    (current_conv_id, target_pid),
                )
            ).fetchall()
        )
        other_conv = await _find_recent_nonempty_conv(db, other_rows, cur_now - timedelta(hours=HANDOFF_LOOKBACK_HOURS))
        if other_conv is not None:
            other_name = str(other_conv["persona_name"] or "另一位夥伴").strip()
            tail = await _fetch_tail_messages(db, int(other_conv["id"]), CONTINUITY_MAX_HANDOFF)
            sec, _ = _format_section(
                [
                    "## Companion Handoff Context (Recent Thread with Another Persona)",
                    (
                        f"Earlier today, the user was chatting with another companion ({other_name}). "
                        f"Read-only factual handoff context—STRICTLY keep YOUR OWN persona voice and "
                        f"NEVER mimic {other_name}'s catchphrases, pronouns, or speech style."
                    ),
                ],
                tail, tz_name, user_label=f"User -> {other_name}", assistant_label=other_name, budget=remaining,
            )
            if sec:
                blocks.append(sec)

    return "\n\n".join(blocks)


__all__ = [
    "CONTINUITY_COMPACT_MAX_CHARS",
    "CONTINUITY_COMPACT_THRESHOLD",
    "CONTINUITY_LOOKBACK_HOURS",
    "CONTINUITY_MAX_HANDOFF",
    "CONTINUITY_MAX_SAME",
    "CONTINUITY_MSG_THRESHOLD",
    "CONTINUITY_PER_MSG_CHARS",
    "CONTINUITY_TOTAL_CHARS",
    "HANDOFF_LOOKBACK_HOURS",
    "build_previous_day_context_block",
]
