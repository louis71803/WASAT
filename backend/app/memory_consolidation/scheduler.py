"""Slow-path APScheduler job (03:30 local) and startup catch-up check for L4 consolidation."""

import logging
from datetime import UTC, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite
from apscheduler.triggers.cron import CronTrigger

from app.agent.context_blocks import FALLBACK_TZ_OFFSETS
from app.agent.persona import get_local_now
from app.core.config import get_settings
from app.core.database import get_db_connection
from app.memory_consolidation.dreamer import get_consolidation_status, run_consolidation
from app.memory_consolidation.store import load_consolidation_config
from app.memory_consolidation.weekly_life import should_collect_weekly_life_summary
from app.scheduler.engine import scheduler_engine

logger = logging.getLogger("memory_consolidation.scheduler")
CONSOLIDATION_JOB_ID = "memory_consolidation_nightly"


def _resolve_safe_tz(tz_name: str) -> ZoneInfo | timezone:
    """Resolve IANA timezone with Windows tzdata-safe fixed-offset fallback."""
    clean = tz_name.strip() or "Asia/Taipei"
    try:
        return ZoneInfo(clean)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        hrs = FALLBACK_TZ_OFFSETS.get(clean)
        if hrs is not None:
            return timezone(timedelta(hours=hrs))
        return UTC


async def run_scheduled_consolidation() -> None:
    """Nightly slow-path job (03:30 local time)."""
    try:
        async with get_db_connection() as db:
            res = await run_consolidation(db, force=False)
            logger.info("Scheduled L4 consolidation finished: status=%s reason=%s", res.status, res.reason)
    except (aiosqlite.Error, OSError, RuntimeError, ValueError) as exc:
        logger.warning("Scheduled L4 consolidation error: %s", exc)


async def check_and_run_startup_consolidation() -> None:
    """Startup catch-up check: run consolidation if cooldown passed and new activity or enabled digest exist."""
    try:
        async with get_db_connection() as db:
            cfg = await load_consolidation_config(db)
            if not cfg["enabled"]:
                return
            status = await get_consolidation_status(db)
            needs_digest = False
            if bool(cfg["auto_digest_enabled"]):
                now_local, _ = get_local_now(str(cfg["timezone"]))
                yesterday_str = (now_local - timedelta(days=1)).date().isoformat()
                diary_row = await (
                    await db.execute("SELECT id FROM diary_entries WHERE entry_date = ? LIMIT 1", (yesterday_str,))
                ).fetchone()
                needs_digest = diary_row is None
            has_prior_dream = bool(cfg["last_run_at"] or status.watermark_message_id > 0)
            needs_weekly_life = (await should_collect_weekly_life_summary(db))[0] if has_prior_dream else False
            if (
                status.pending_messages > 0
                or status.pending_signals > 0
                or status.pending_diaries > 0
                or needs_digest
                or needs_weekly_life
            ):
                res = await run_consolidation(db, force=False)
                logger.info("Startup L4 consolidation check: status=%s reason=%s", res.status, res.reason)
    except (aiosqlite.Error, OSError, RuntimeError, ValueError) as exc:
        logger.warning("Startup L4 consolidation check failed: %s", exc)


def register_consolidation_scheduler(tz_name: str | None = None) -> None:
    """Register daily 03:30 local-time APScheduler cron job for L4 dreaming."""
    target_tz = (tz_name or "").strip() or get_settings().wasat_timezone
    tz = _resolve_safe_tz(target_tz)

    trigger = CronTrigger(hour=3, minute=30, timezone=tz)
    scheduler_engine.scheduler.add_job(
        run_scheduled_consolidation,
        trigger=trigger,
        id=CONSOLIDATION_JOB_ID,
        replace_existing=True,
    )
    logger.info("L4 memory consolidation nightly job registered at 03:30 (%s)", tz)
