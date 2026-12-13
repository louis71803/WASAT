"""APScheduler background job registration and dynamic reload for Google bidirectional pull."""

import logging

import aiosqlite
from apscheduler.triggers.interval import IntervalTrigger

from app.integrations.google.oauth_base import get_google_runtime_config
from app.integrations.google.pull_service import run_google_pull_cycle
from app.scheduler.engine import scheduler_engine

logger = logging.getLogger("integrations.google.scheduler")
GOOGLE_PULL_JOB_ID = "sync_google_pull_job"


async def sync_google_pull_job() -> None:
    """Scheduled task for APScheduler to pull latest changes from Google Calendar and Tasks."""
    try:
        cal_cnt, task_cnt = await run_google_pull_cycle()
        if cal_cnt > 0 or task_cnt > 0:
            logger.info("Google incremental pull completed: %d events, %d tasks", cal_cnt, task_cnt)
    except (OSError, RuntimeError, ValueError) as exc:  # pragma: no cover
        logger.warning("Error in sync_google_pull_job: %s", exc)


async def reload_google_pull_scheduler(db: aiosqlite.Connection) -> None:
    """Register, update, or remove the background pull job according to runtime configuration."""
    cfg = await get_google_runtime_config(db)
    sched = scheduler_engine.scheduler
    has_job = sched.get_job(GOOGLE_PULL_JOB_ID) is not None

    if not (cfg.enabled and cfg.bidirectional_enabled):
        if has_job:
            sched.remove_job(GOOGLE_PULL_JOB_ID)
            logger.info("Removed Google pull job (disabled)")
        return

    interval_min = cfg.pull_interval_minutes or 10
    trigger = IntervalTrigger(minutes=interval_min)

    if has_job:
        sched.modify_job(GOOGLE_PULL_JOB_ID, trigger=trigger)
        logger.info("Updated Google pull job interval to %d minutes", interval_min)
    else:
        sched.add_job(
            sync_google_pull_job,
            trigger=trigger,
            id=GOOGLE_PULL_JOB_ID,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        logger.info("Registered Google pull job (interval: %d minutes)", interval_min)


__all__ = [
    "GOOGLE_PULL_JOB_ID",
    "reload_google_pull_scheduler",
    "sync_google_pull_job",
]
