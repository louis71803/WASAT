"""Daily 04:15 rolling snapshot scheduler registration and startup catch-up."""

from __future__ import annotations

import logging
import sqlite3
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.backup.service import DEFAULT_RETENTION_COUNT, run_daily_auto_snapshot
from app.core.config import get_settings

logger = logging.getLogger("backup.scheduler")
DAILY_BACKUP_JOB_ID = "daily_auto_db_snapshot"


def _resolve_timezone(tz_name: str | None) -> tuple[ZoneInfo, str]:
    raw = (tz_name or get_settings().wasat_timezone or "UTC").strip()
    try:
        return ZoneInfo(raw), raw
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return ZoneInfo("UTC"), "UTC"


async def run_scheduled_daily_snapshot(tz_name: str | None = None) -> None:
    """Background cron handler creating today's rolling SQLite snapshot."""
    _, resolved_name = _resolve_timezone(tz_name)
    try:
        snap = await run_daily_auto_snapshot(
            retention=DEFAULT_RETENTION_COUNT,
            force=False,
            tz_name=resolved_name,
        )
        if snap:
            logger.info("Created daily rolling snapshot: %s (%d bytes)", snap.filename, snap.size_bytes)
    except (sqlite3.Error, OSError, ValueError) as exc:
        logger.warning("Daily rolling snapshot skipped/failed: %s", exc)


async def check_and_run_startup_snapshot(tz_name: str | None = None) -> None:
    """Non-blocking startup check ensuring today's snapshot exists."""
    await run_scheduled_daily_snapshot(tz_name=tz_name)


def register_backup_scheduler(
    scheduler: AsyncIOScheduler,
    tz_name: str | None = None,
) -> None:
    """Register daily 04:15 rolling snapshot job on the shared AsyncIOScheduler."""
    tz, resolved_name = _resolve_timezone(tz_name)
    trigger = CronTrigger(hour=4, minute=15, timezone=tz)
    scheduler.add_job(
        run_scheduled_daily_snapshot,
        trigger=trigger,
        id=DAILY_BACKUP_JOB_ID,
        kwargs={"tz_name": resolved_name},
        replace_existing=True,
    )
    logger.info("Daily rolling backup job registered at 04:15 (%s)", resolved_name)
