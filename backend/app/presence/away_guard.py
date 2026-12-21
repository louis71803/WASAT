"""Read-only SQLite schedule guard for presence break engine (zero imports from agent/proactive/decision/llm)."""

import asyncio
import re
from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite

from app.core.config import get_settings
from app.core.events import ScheduleDeskVerdictRequestedEvent, event_bus
from app.core.schedule_verdict_cache import schedule_verdict_cache
from app.core.schema_ddl_memory import DEFAULT_DESK_WHITELIST_KEYWORDS
from app.presence.schemas import BreakConfig
from app.scheduler.pomodoro import pomodoro_manager

_WARMUP_TASKS: set[asyncio.Task[None]] = set()

_KEYWORD_SPLIT_RE = re.compile(r"[,，、\n]+")
_FALLBACK_OFFSETS = {
    "Asia/Taipei": 8,
    "Asia/Tokyo": 9,
    "UTC": 0,
    "Europe/Dublin": 0,
    "Europe/London": 0,
    "Europe/Berlin": 1,
    "America/New_York": -5,
}


def _parse_keywords(raw: str | None) -> list[str]:
    if not raw:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for token in _KEYWORD_SPLIT_RE.split(raw):
        cleaned = token.strip().lower()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out


def _local_tz(tz_name: str) -> timezone | ZoneInfo:
    clean = tz_name.strip() or "Asia/Taipei"
    try:
        return ZoneInfo(clean)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return timezone(timedelta(hours=_FALLBACK_OFFSETS.get(clean, 8)))


def _parse_non_all_day_bounds(
    start_raw: str | None,
    end_raw: str | None,
    local_tz: timezone | ZoneInfo,
) -> tuple[datetime, datetime] | None:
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


async def is_in_away_schedule(
    db: aiosqlite.Connection,
    now_utc: datetime | None = None,
) -> bool:
    """Return True if user is currently in a non-desk active schedule (e.g. sports, dinner, outing)."""
    ref_utc = now_utc or datetime.now(UTC)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=UTC)

    tz_row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone
    tzinfo = _local_tz(tz_name)

    wl_row = await (
        await db.execute("SELECT value FROM app_settings WHERE key = 'proactive_desk_whitelist_keywords'")
    ).fetchone()
    desk_kw = _parse_keywords(str(wl_row["value"]) if wl_row is not None else DEFAULT_DESK_WHITELIST_KEYWORDS)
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
    for row in fact_rows:
        exp = str(dict(row).get("expires_at") or "").strip()
        if exp:
            try:
                exp_dt = datetime.fromisoformat(exp)
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=UTC)
                if exp_dt <= ref_utc:
                    continue
            except ValueError:
                pass
        key = str(row["fact_key"])
        val = str(row["fact_value"] or "")
        if key == "desk_work_keywords":
            for kw in _parse_keywords(val):
                if kw not in desk_kw:
                    desk_kw.append(kw)
        elif key == "away_schedule_keywords":
            for kw in _parse_keywords(val):
                if kw not in away_kw:
                    away_kw.append(kw)

    local_date = ref_utc.astimezone(tzinfo).date()
    win_start = (local_date - timedelta(days=2)).isoformat()
    win_end = (local_date + timedelta(days=2)).isoformat()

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

    for row in sched_rows:
        bounds = _parse_non_all_day_bounds(row["start_at"], row["end_at"], tzinfo)
        if bounds is None:
            continue
        start_utc, end_utc = bounds
        if not (start_utc <= ref_utc <= end_utc):
            continue
        sched_id = int(row["id"])
        title = str(row["title"] or "").strip()
        title_lower = title.lower()
        if away_kw and any(kw in title_lower for kw in away_kw):
            return True
        if desk_kw and any(kw in title_lower for kw in desk_kw):
            continue
        cached = schedule_verdict_cache.get(sched_id, title, ref_utc)
        if cached is True:
            continue
        if cached is False or schedule_verdict_cache.is_in_cooldown(sched_id, title, ref_utc):
            return True
        # Non-blocking background cache warmup via EventBus (zero LLM latency in presence tick)
        try:
            task = asyncio.get_running_loop().create_task(
                event_bus.publish(
                    ScheduleDeskVerdictRequestedEvent(
                        schedule_id=sched_id,
                        title=title,
                        description=str(row["description"] or "").strip(),
                        end_utc_iso=end_utc.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    )
                )
            )
            _WARMUP_TASKS.add(task)
            task.add_done_callback(_WARMUP_TASKS.discard)
        except RuntimeError:
            pass
        return True
    return False


async def evaluate_break_pause_reason(
    db: aiosqlite.Connection,
    *,
    cfg: BreakConfig,
    is_fullscreen: bool,
    now: datetime,
) -> str | None:
    """Evaluate optional health-first pause guards; return pause reason or None."""
    if cfg.break_pause_during_fullscreen and is_fullscreen:
        return "fullscreen"
    if cfg.break_pause_during_pomodoro and pomodoro_manager.get_status().status == "running":
        return "pomodoro"
    if cfg.break_pause_during_away_schedule and await is_in_away_schedule(db, now_utc=now):
        return "away_schedule"
    return None
