"""APScheduler job registration and synchronization for proactive companion rules."""

import logging
import sqlite3
from datetime import UTC, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import get_settings
from app.core.database import get_db_connection
from app.proactive.interest_share import run_opportunistic_interest_share
from app.proactive.open_loop_care import run_opportunistic_open_loop_care
from app.proactive.schemas import ProactiveRuleResponse
from app.proactive.service import (
    REVIEW_RULE_TYPES,
    get_proactive_config,
    list_proactive_rules,
    trigger_proactive_rule,
)
from app.scheduler.engine import scheduler_engine

logger = logging.getLogger("proactive.scheduler")

JOB_PREFIX = "proactive_rule_"
OPEN_LOOP_CARE_JOB_ID = "proactive_open_loop_opportunistic_care"
INTEREST_SHARE_JOB_ID = "proactive_interest_share"
FALLBACK_OFFSETS: dict[str, int] = {
    "Asia/Taipei": 8,
    "Asia/Tokyo": 9,
    "UTC": 0,
    "Europe/Dublin": 0,
    "Europe/London": 0,
    "Europe/Berlin": 1,
    "America/New_York": -5,
}


def _resolve_tzinfo(tz_name: str) -> ZoneInfo | timezone:
    clean = tz_name.strip() or "Asia/Taipei"
    try:
        return ZoneInfo(clean)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        hrs = FALLBACK_OFFSETS.get(clean, 8)
        return timezone(timedelta(hours=hrs))


def _parse_hour_minute(hhmm: str | None) -> tuple[int, int]:
    if not hhmm:
        return 15, 0
    try:
        parts = hhmm.strip().split(":")
        return max(0, min(23, int(parts[0]))), max(0, min(59, int(parts[1])))
    except (ValueError, IndexError):
        return 15, 0


def build_rule_trigger(
    rule: ProactiveRuleResponse,
    tz_name: str,
) -> IntervalTrigger | CronTrigger:
    """Construct an APScheduler trigger for a proactive rule in the user's IANA timezone."""
    tz = _resolve_tzinfo(tz_name)
    t_type = rule.trigger_type

    if t_type == "interval":
        mins = max(5, int(rule.interval_minutes or 60))
        return IntervalTrigger(minutes=mins, timezone=tz)

    hour, minute = _parse_hour_minute(rule.time_of_day)

    if t_type == "weekly":
        dow = (rule.day_of_week or "sun").strip().lower()
        return CronTrigger(day_of_week=dow, hour=hour, minute=minute, timezone=tz)

    if t_type == "monthly":
        dom = max(1, min(28, int(rule.day_of_month or 1)))
        return CronTrigger(day=dom, hour=hour, minute=minute, timezone=tz)

    if t_type == "cron" and rule.cron_expr:
        try:
            return CronTrigger.from_crontab(rule.cron_expr.strip(), timezone=tz)
        except ValueError:
            pass

    return CronTrigger(hour=hour, minute=minute, timezone=tz)


async def _run_scheduled_rule(rule_id: int) -> None:
    """Background callback invoked by APScheduler when a rule fires."""
    try:
        async with get_db_connection() as db:
            await trigger_proactive_rule(db, rule_id, force=False)
    except (sqlite3.Error, OSError, RuntimeError, ValueError) as exc:  # pragma: no cover
        logger.warning("Proactive rule %s execution failed: %s", rule_id, exc)


async def _run_scheduled_open_loop_care() -> None:
    """Non-alarm periodic check (every 23m) for opportunistic open-loop care."""
    try:
        async with get_db_connection() as db:
            await run_opportunistic_open_loop_care(db, force=False)
    except (sqlite3.Error, OSError, RuntimeError, ValueError) as exc:  # pragma: no cover
        logger.warning("Opportunistic open-loop care check failed: %s", exc)


async def _run_scheduled_interest_share() -> None:
    """Non-alarm periodic check (every 47m) for opportunistic interest sharing."""
    try:
        async with get_db_connection() as db:
            await run_opportunistic_interest_share(db, force=False)
    except (sqlite3.Error, OSError, RuntimeError, ValueError) as exc:  # pragma: no cover
        logger.warning("Opportunistic interest share check failed: %s", exc)


async def sync_proactive_jobs(db: aiosqlite.Connection | None = None) -> int:
    """Synchronize enabled proactive_rules into APScheduler; returns count of scheduled jobs."""
    sched = scheduler_engine.scheduler

    for job in list(sched.get_jobs()):
        if job.id.startswith(JOB_PREFIX) or job.id in (OPEN_LOOP_CARE_JOB_ID, INTEREST_SHARE_JOB_ID):
            sched.remove_job(job.id)

    async def _load_and_register(conn: aiosqlite.Connection) -> int:
        cfg = await get_proactive_config(conn)
        if not cfg.proactive_enabled or not cfg.feature_proactive_enabled:
            return 0

        tz_cur = await conn.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
        tz_row = await tz_cur.fetchone()
        tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone

        rules = await list_proactive_rules(conn)
        count = 0
        for r in rules:
            if not r.enabled:
                continue
            if r.rule_type in REVIEW_RULE_TYPES and not cfg.feature_reviews_enabled:
                continue
            trigger = build_rule_trigger(r, tz_name)
            sched.add_job(
                _run_scheduled_rule,
                trigger=trigger,
                args=[r.id],
                id=f"{JOB_PREFIX}{r.id}",
                replace_existing=True,
            )
            count += 1
        if cfg.open_loop_opportunistic_care_enabled:
            sched.add_job(
                _run_scheduled_open_loop_care,
                trigger=IntervalTrigger(minutes=23, timezone=_resolve_tzinfo(tz_name)),
                id=OPEN_LOOP_CARE_JOB_ID,
                replace_existing=True,
            )
        sched.add_job(
            _run_scheduled_interest_share,
            trigger=IntervalTrigger(minutes=47, timezone=_resolve_tzinfo(tz_name)),
            id=INTEREST_SHARE_JOB_ID,
            replace_existing=True,
        )
        return count

    if db is not None:
        return await _load_and_register(db)
    async with get_db_connection() as conn:
        return await _load_and_register(conn)


__all__ = [
    "INTEREST_SHARE_JOB_ID",
    "JOB_PREFIX",
    "OPEN_LOOP_CARE_JOB_ID",
    "UTC",
    "build_rule_trigger",
    "sync_proactive_jobs",
]
