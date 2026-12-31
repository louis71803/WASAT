"""FastAPI lifespan management extracted from main.py."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agent.attachments import (
    register_attachment_cleanup_scheduler,
    run_scheduled_attachment_cleanup,
)
from app.agent.daily_rotation import archive_stale_daily_conversations
from app.agent.persona import ensure_default_persona
from app.agent.vector_memory import bind_vector_memory_events
from app.backup.scheduler import (
    check_and_run_startup_snapshot,
    register_backup_scheduler,
)
from app.channels.discord.config import get_discord_runtime_config
from app.channels.discord.manager import discord_bot_manager, is_discord_installed
from app.core.database import get_db_connection, init_db
from app.cubic_gateway.hub import cubic_hub
from app.decision.service import bind_decision_events
from app.integrations.google.scheduler import reload_google_pull_scheduler
from app.integrations.google.sync_service import bind_google_sync_event_bus
from app.memory_consolidation.dreamer import bind_consolidation_events
from app.memory_consolidation.scheduler import (
    check_and_run_startup_consolidation,
    register_consolidation_scheduler,
)
from app.notifications.service import bind_notification_schedule_sync
from app.presence.engine import presence_engine
from app.proactive.break_bridge import bind_break_bridge_event_bus
from app.proactive.interest_feedback import bind_interest_feedback_events
from app.proactive.scheduler import sync_proactive_jobs
from app.proactive.service import bind_proactive_event_bus
from app.reports.scheduler import (
    check_and_run_missed_monthly_report,
    register_monthly_report_scheduler,
)
from app.scheduler.engine import scheduler_engine
from app.scheduler.service import cleanup_past_pending_schedules
from app.scheduler.sync_hooks import bind_scheduler_notification_sync
from app.settings.providers import ensure_default_provider


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite WAL DB, defaults, startup cleanups, EventBus, and schedulers."""
    await init_db()
    db_timezone: str | None = None
    async with get_db_connection() as db:
        await ensure_default_persona(db)
        await ensure_default_provider(db)
        await cleanup_past_pending_schedules(db)
        await archive_stale_daily_conversations(db)
        tz_row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
        if tz_row and str(tz_row["value"]).strip():
            db_timezone = str(tz_row["value"]).strip()
    cubic_hub.bind_event_bus()
    cubic_hub.start_idle_sync()
    bind_proactive_event_bus()
    bind_break_bridge_event_bus()
    bind_interest_feedback_events()
    bind_notification_schedule_sync()
    bind_scheduler_notification_sync()
    bind_google_sync_event_bus()
    bind_vector_memory_events()
    bind_decision_events()
    bind_consolidation_events()
    presence_engine.bind_event_bus()
    presence_engine.start()
    discord_bot_manager.bind_event_bus()
    scheduler_engine.start()
    register_monthly_report_scheduler()
    register_consolidation_scheduler(tz_name=db_timezone)
    register_attachment_cleanup_scheduler(tz_name=db_timezone)
    register_backup_scheduler(scheduler_engine.scheduler, tz_name=db_timezone)
    asyncio.create_task(check_and_run_missed_monthly_report())
    asyncio.create_task(check_and_run_startup_consolidation())
    asyncio.create_task(run_scheduled_attachment_cleanup())
    asyncio.create_task(check_and_run_startup_snapshot(tz_name=db_timezone))
    async with get_db_connection() as db:
        await sync_proactive_jobs(db)
        await reload_google_pull_scheduler(db)
        discord_cfg = await get_discord_runtime_config(db)
        if discord_cfg.enabled and discord_cfg.bot_token and is_discord_installed():
            await discord_bot_manager.start(db)
    try:
        yield
    finally:
        await discord_bot_manager.stop()
        presence_engine.stop()
        cubic_hub.stop_idle_sync()
        scheduler_engine.stop()
