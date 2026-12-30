"""Zero-token Option B + L1-linked desk context guard for proactive reminders."""

import re
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from app.agent.persona import get_local_now
from app.core.config import get_settings
from app.core.schedule_verdict_cache import schedule_verdict_cache
from app.core.schema_ddl_memory import DEFAULT_DESK_WHITELIST_KEYWORDS
from app.decision.service import SCHEDULE_GUARD_MIN_CONFIDENCE, decide_desk_schedule
from app.presence.engine import presence_engine
from app.proactive.schemas import ProactiveRuleResponse
from app.scheduler.pomodoro import pomodoro_manager

_KEYWORD_SPLIT_RE = re.compile(r"[,，、\n]+")


def parse_keywords(raw: str | None) -> list[str]:
    """Split comma/enumeration/newline-separated keywords into lowercase deduplicated tokens."""
    if not raw:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for token in _KEYWORD_SPLIT_RE.split(raw):
        cleaned = token.strip().lower()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def _is_not_expired(expires_at: str | None, ref_utc: datetime) -> bool:
    raw = (expires_at or "").strip()
    if not raw:
        return True
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt > ref_utc
    except ValueError:
        return True


def _parse_non_all_day_bounds(
    start_raw: str | None,
    end_raw: str | None,
    local_tz: Any,
) -> tuple[datetime, datetime] | None:
    """Parse start/end ISO strings into UTC bounds; return None for all-day or invalid items."""
    clean_start = (start_raw or "").strip()
    clean_end = (end_raw or "").strip()
    if not clean_start or len(clean_start) <= 10:
        return None
    try:
        start_dt = datetime.fromisoformat(clean_start)
    except ValueError:
        return None
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=local_tz)

    if not clean_end:
        end_dt = start_dt + timedelta(minutes=60)
    else:
        if len(clean_end) <= 10:
            return None
        try:
            end_dt = datetime.fromisoformat(clean_end)
        except ValueError:
            end_dt = start_dt + timedelta(minutes=60)
        if end_dt.tzinfo is None:
            end_dt = end_dt.replace(tzinfo=local_tz)

    duration_sec = (end_dt - start_dt).total_seconds()
    if duration_sec < 0 or duration_sec >= 1430 * 60:
        return None
    return start_dt.astimezone(UTC), end_dt.astimezone(UTC)


def _matches_any(title_lower: str, keywords: list[str]) -> bool:
    return any(kw in title_lower for kw in keywords)


async def _load_keyword_sets(
    db: aiosqlite.Connection,
    ref_utc: datetime,
) -> tuple[list[str], list[str]]:
    """Return (desk_whitelist_keywords, away_blacklist_keywords) from app_settings + L1 facts."""
    row = await (
        await db.execute(
            "SELECT value FROM app_settings WHERE key = 'proactive_desk_whitelist_keywords'"
        )
    ).fetchone()
    raw_sys = str(row["value"]) if row is not None else DEFAULT_DESK_WHITELIST_KEYWORDS
    desk_kw = parse_keywords(raw_sys)
    away_kw: list[str] = []

    fact_rows = await (
        await db.execute(
            """
            SELECT fact_key, fact_value, expires_at
            FROM user_profile_facts
            WHERE status = 'active'
              AND category = 'proactive'
              AND fact_key IN ('desk_work_keywords', 'away_schedule_keywords')
            """
        )
    ).fetchall()
    for f in fact_rows:
        if not _is_not_expired(dict(f).get("expires_at"), ref_utc):
            continue
        fkey = str(f["fact_key"])
        fval = str(f["fact_value"] or "")
        if fkey == "desk_work_keywords":
            for kw in parse_keywords(fval):
                if kw not in desk_kw:
                    desk_kw.append(kw)
        elif fkey == "away_schedule_keywords":
            for kw in parse_keywords(fval):
                if kw not in away_kw:
                    away_kw.append(kw)

    return desk_kw, away_kw


def _parse_bool_flag(raw: str | None) -> bool:
    return (raw or "").strip().lower() in ("1", "true", "yes", "on")


async def _is_presence_guard_active(db: aiosqlite.Connection) -> bool:
    """Return True when either host presence tracking or the break engine is enabled."""
    rows = await (
        await db.execute(
            """
            SELECT key, value FROM app_settings
            WHERE key IN ('presence_host_enabled', 'break_engine_enabled')
            """
        )
    ).fetchall()
    return any(_parse_bool_flag(str(row["value"])) for row in rows)


async def evaluate_desk_context_guard(
    db: aiosqlite.Connection,
    rule: ProactiveRuleResponse,
    now_utc: datetime | None = None,
) -> tuple[bool, str | None]:
    """Return (allowed, skipped_reason) using host presence, Pomodoro, schedules, and L1 keywords.

    Priority:
      0. If presence_host_enabled or break_engine_enabled is true:
         - presence_state == 'away' -> silence ('user_away_from_desk')
         - presence_state == 'idle' -> silence ('user_idle_from_desk')
      1. Pomodoro running -> silence ('pomodoro_running')
      2. Active non-all-day schedule matching L1 away_schedule_keywords -> MUST silence
      3. Active non-all-day schedule matching L1 desk_work_keywords or system desk whitelist -> allow
      4. Any other active non-all-day schedule -> silence ('busy_in_schedule: <title>')
    """
    if not rule.desk_only:
        return True, None

    if await _is_presence_guard_active(db):
        status = await presence_engine.get_status(db, now_utc=now_utc)
        if status.presence_state == "away":
            return False, "user_away_from_desk"
        if status.presence_state == "idle":
            return False, "user_idle_from_desk"

    if pomodoro_manager.get_status().status == "running":
        return False, "pomodoro_running"

    return await evaluate_active_schedule_busy(db, now_utc=now_utc)


async def evaluate_active_schedule_busy(
    db: aiosqlite.Connection,
    now_utc: datetime | None = None,
) -> tuple[bool, str | None]:
    """Return (allowed, busy_reason) for active non-all-day schedules using L1 keywords and Gate 3."""
    tz_row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone
    now_local, _ = get_local_now(tz_name, now_utc=now_utc)
    ref_utc = now_local.astimezone(UTC)

    desk_kw, away_kw = await _load_keyword_sets(db, ref_utc)

    win_start = (now_local.date() - timedelta(days=2)).isoformat()
    win_end = (now_local.date() + timedelta(days=2)).isoformat()

    sched_rows = await (
        await db.execute(
            """
            SELECT id, title, description, start_at, end_at
            FROM schedule_items
            WHERE kind = 'schedule'
              AND status NOT IN ('cancelled', 'done')
              AND start_at IS NOT NULL
              AND substr(start_at, 1, 10) >= ?
              AND substr(start_at, 1, 10) <= ?
            """,
            (win_start, win_end),
        )
    ).fetchall()

    active_items: list[tuple[int, str, str, datetime]] = []
    for row in sched_rows:
        bounds = _parse_non_all_day_bounds(row["start_at"], row["end_at"], now_local.tzinfo)
        if bounds is None:
            continue
        start_utc, end_utc = bounds
        if start_utc <= ref_utc <= end_utc:
            active_items.append((
                int(row["id"]),
                str(row["title"] or "").strip() or "進行中行程",
                str(row["description"] or "").strip(),
                end_utc,
            ))

    if not active_items:
        return True, None

    # Priority 1: L1 away_schedule_keywords ALWAYS overrides whitelist & Decision
    for _, title, _, _ in active_items:
        if away_kw and _matches_any(title.lower(), away_kw):
            return False, f"busy_in_schedule: {title}"

    # Priority 2 & 3: L1 desk_work_keywords/system whitelist, else Gate 3 cache/semantic check
    for sched_id, title, desc, end_utc in active_items:
        if desk_kw and _matches_any(title.lower(), desk_kw):
            continue
        cached = schedule_verdict_cache.get(sched_id, title, ref_utc)
        if cached is True:
            continue
        if cached is False or schedule_verdict_cache.is_in_cooldown(sched_id, title, ref_utc):
            return False, f"busy_in_schedule: {title}"
        verdict = await decide_desk_schedule(db, title=title, description=desc)
        if not verdict.used_fallback and verdict.confidence >= SCHEDULE_GUARD_MIN_CONFIDENCE:
            schedule_verdict_cache.set(sched_id, title, verdict.is_desk_work, end_utc, reason=verdict.reason)
            if verdict.is_desk_work:
                continue
        elif verdict.used_fallback:
            schedule_verdict_cache.record_failure(sched_id, title, now_utc=ref_utc)
        return False, f"busy_in_schedule: {title}"

    return True, None
