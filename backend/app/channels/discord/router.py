"""FastAPI router for /api/v1/channels/discord endpoints."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, status

from app.channels.discord.config import update_discord_config
from app.channels.discord.manager import discord_bot_manager
from app.channels.discord.schemas import (
    DiscordConfigUpdate,
    DiscordStatusResponse,
    TestNotifyResponse,
)
from app.core.database import get_db

router = APIRouter(prefix="/api/v1/channels/discord", tags=["channels-discord"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/status", response_model=DiscordStatusResponse)
async def get_discord_status(db: DbConn) -> DiscordStatusResponse:
    """Return runtime execution status, bot user name, and masked configuration."""
    return await discord_bot_manager.get_status(db)


@router.put("/config", response_model=DiscordStatusResponse)
async def save_discord_config(
    payload: DiscordConfigUpdate,
    db: DbConn,
) -> DiscordStatusResponse:
    """Update Discord configuration and dynamically start/stop/restart the bot without server restart."""
    await update_discord_config(db, payload)
    await discord_bot_manager.restart(db)
    return await discord_bot_manager.get_status(db)


@router.post("/start", response_model=DiscordStatusResponse)
async def start_discord_bot(db: DbConn) -> DiscordStatusResponse:
    """Manually start the Discord bot background task."""
    await discord_bot_manager.start(db)
    return await discord_bot_manager.get_status(db)


@router.post("/stop", response_model=DiscordStatusResponse)
async def stop_discord_bot(db: DbConn) -> DiscordStatusResponse:
    """Manually stop the Discord bot background task."""
    await discord_bot_manager.stop()
    return await discord_bot_manager.get_status(db)


@router.post("/test-notify", response_model=TestNotifyResponse)
async def test_discord_notify(db: DbConn) -> TestNotifyResponse:
    """Send a test push notification to notify_channel_id or allowed DM."""
    res = await discord_bot_manager.send_test_notification(db)
    if not res.ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=res.message,
        )
    return res
