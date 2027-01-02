"""Scheduler registration and missed-run check for monthly reports (1st of month 09:00 + Docker late catch-up)."""

import logging
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiosqlite
from app.core.config import get_settings
from app.core.database import get_db_connection
from app.reports.service import generate_monthly_report, get_monthly_report
from app.reports.weekly_service import generate_weekly_review
from app.scheduler.engine import scheduler_engine
from app.settings.service import get_runtime_settings
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger("reports.scheduler")
MONTHLY_REPORT_JOB_ID = "monthly_summary_report"
WEEKLY_REVIEW_PREGEN_JOB_ID = "weekly_review_sunday_pregen"


def _get_previous_month_str(today: date) -> str:
    """Return YYYY-MM for the month prior to today."""
    if today.month == 1:
        return f"{today.year - 1}-12"
    return f"{today.year}-{today.month - 1:02d}"


async def run_monthly_report_job() -> None:
    """Scheduled task executed on the 1st of every month at 09:00."""
    logger.info("Executing scheduled monthly report job...")
    async with get_db_connection() as db:
        settings = await get_runtime_settings(db)
        if not settings.feature_reviews_enabled:
            logger.info("feature_reviews_enabled is false, skipping monthly report.")
            return

        try:
            tz = ZoneInfo(settings.timezone)
        except (ZoneInfoNotFoundError, ValueError, KeyError):
            tz = ZoneInfo("UTC")
        today = datetime.now(tz).date()
        prev_month = _get_previous_month_str(today)
        try:
            await generate_monthly_report(db, prev_month, push=True)
            logger.info("Successfully generated and pushed scheduled monthly report for %s", prev_month)
        except (aiosqlite.Error, OSError, ValueError, KeyError) as exc:
            logger.error("Failed to generate scheduled monthly report: %s", exc)


async def check_and_run_missed_monthly_report() -> None:
    """Check if Docker started late (between 1st 09:00 and 7th) and missed the report for prev_month.

    Avoid running if there are 0 local items/habits to prevent spamming on a clean install.
    """
    try:
        async with get_db_connection() as db:
            settings = await get_runtime_settings(db)
            if not settings.feature_reviews_enabled:
                return

            try:
                tz = ZoneInfo(settings.timezone)
            except (ZoneInfoNotFoundError, ValueError, KeyError):
                tz = ZoneInfo("UTC")

            now = datetime.now(tz)
            today = now.date()

            # Only catch up if we are between the 1st and 7th of the month
            if not (1 <= today.day <= 7):
                return
            # If today is the 1st, make sure it's past 09:00
            if today.day == 1 and now.hour < 9:
                return

            prev_month = _get_previous_month_str(today)
            existing = await get_monthly_report(db, prev_month)
            if existing is not None:
                return  # Already generated!

            # Check if there is at least one schedule_item, habit, or draft in DB to prevent fresh install spam
            cur = await db.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM schedule_items) +
                    (SELECT COUNT(*) FROM habits) +
                    (SELECT COUNT(*) FROM transaction_drafts) AS total_cnt
                """
            )
            row = await cur.fetchone()
            if not row or int(row["total_cnt"]) == 0:
                return

            logger.info("Late Docker start detected: running missed monthly report for %s...", prev_month)
            await generate_monthly_report(db, prev_month, push=True)
            logger.info("Missed monthly report for %s generated and pushed.", prev_month)
    except (aiosqlite.Error, OSError, ValueError, KeyError) as exc:
        logger.warning("Error during check_and_run_missed_monthly_report: %s", exc)


async def run_weekly_review_pregen_job() -> None:
    """Silently pre-generate this week's weekly review draft on Sunday 20:25 (zero duplicate push)."""
    logger.info("Executing silent Sunday 20:25 weekly review pre-generation...")
    async with get_db_connection() as db:
        settings = await get_runtime_settings(db)
        if not settings.feature_reviews_enabled:
            logger.info("feature_reviews_enabled is false, skipping weekly review pre-gen.")
            return
        try:
            review = await generate_weekly_review(db, None)
            logger.info("Silently pre-generated weekly review draft for %s", review.week_id)
        except (aiosqlite.Error, OSError, ValueError, KeyError) as exc:
            logger.warning("Failed to pre-generate weekly review draft: %s", exc)


def register_monthly_report_scheduler() -> None:
    """Register monthly report (1st 09:00) and Sunday 20:25 silent weekly pre-gen jobs."""
    settings = get_settings()
    try:
        tz = ZoneInfo(settings.wasat_timezone)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        tz = ZoneInfo("UTC")

    trigger = CronTrigger(day=1, hour=9, minute=0, timezone=tz)
    scheduler_engine.scheduler.add_job(
        run_monthly_report_job,
        trigger=trigger,
        id=MONTHLY_REPORT_JOB_ID,
        replace_existing=True,
    )
    weekly_trigger = CronTrigger(day_of_week="sun", hour=20, minute=25, timezone=tz)
    scheduler_engine.scheduler.add_job(
        run_weekly_review_pregen_job,
        trigger=weekly_trigger,
        id=WEEKLY_REVIEW_PREGEN_JOB_ID,
        replace_existing=True,
    )
    logger.info("Monthly (1st 09:00) and weekly pre-gen (Sun 20:25) report jobs registered (%s)", tz)
