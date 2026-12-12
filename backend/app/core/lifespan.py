"""FastAPI lifespan management extracted from main.py."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agent.persona import ensure_default_persona
from app.core.database import get_db_connection, init_db
from app.cubic_gateway.hub import cubic_hub
from app.proactive.scheduler import sync_proactive_jobs
from app.scheduler.engine import scheduler_engine
from app.settings.providers import ensure_default_provider


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite WAL DB, defaults, Cubic EventBus + IDLE sync, and APScheduler."""
    await init_db()
    async with get_db_connection() as db:
        await ensure_default_persona(db)
        await ensure_default_provider(db)
    cubic_hub.bind_event_bus()
    cubic_hub.start_idle_sync()
    scheduler_engine.start()
    async with get_db_connection() as db:
        await sync_proactive_jobs(db)
    try:
        yield
    finally:
        cubic_hub.stop_idle_sync()
        scheduler_engine.stop()
