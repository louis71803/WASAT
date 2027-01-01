"""Shared pytest fixtures isolating SQLite database, EventBus, and LLM overrides per test."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from app.core.database import set_db_path_override
from app.core.events import event_bus
from app.llm.factory import set_llm_client_override


@pytest.fixture(autouse=True)
def isolated_test_env(tmp_path: Path) -> Iterator[Path]:
    """Redirect SQLite DB and secret key generation to a temporary directory per test."""
    # Clean up Discord bot manager, presence engine, and Pomodoro manager state between tests
    from app.channels.discord.manager import discord_bot_manager
    from app.channels.discord.reactions import (
        _BOT_MESSAGE_CACHE,
        _BOT_STICKER_MSG_IDS,
        _NOTIFY_MESSAGE_CACHE,
    )
    from app.core.schedule_verdict_cache import schedule_verdict_cache
    from app.decision.avatar_capabilities import clear_avatar_capabilities_cache
    from app.decision.service import clear_recent_traces
    from app.finance.firefly_reports import clear_firefly_report_cache
    from app.integrations.google.oauth import clear_pending_oauth_states
    from app.llm.sampling import clear_sampling_capability_cache
    from app.presence.engine import presence_engine
    from app.scheduler.pomodoro import pomodoro_manager
    discord_bot_manager._client = None
    discord_bot_manager._tree = None
    discord_bot_manager._task = None
    discord_bot_manager._last_error = None
    _BOT_MESSAGE_CACHE.clear()
    _BOT_STICKER_MSG_IDS.clear()
    _NOTIFY_MESSAGE_CACHE.clear()
    schedule_verdict_cache.clear()
    clear_avatar_capabilities_cache()
    clear_recent_traces()
    clear_firefly_report_cache()
    clear_pending_oauth_states()
    clear_sampling_capability_cache()
    pomodoro_manager.reset()
    presence_engine.reset_runtime()

    test_db = tmp_path / "test_wasat.db"
    set_db_path_override(test_db)
    event_bus.clear()
    set_llm_client_override(None)
    try:
        yield test_db
    finally:
        presence_engine.reset_runtime()
        pomodoro_manager.reset()
        clear_sampling_capability_cache()
        clear_pending_oauth_states()
        clear_firefly_report_cache()
        clear_avatar_capabilities_cache()
        clear_recent_traces()
        schedule_verdict_cache.clear()
        _BOT_MESSAGE_CACHE.clear()
        _BOT_STICKER_MSG_IDS.clear()
        _NOTIFY_MESSAGE_CACHE.clear()
        discord_bot_manager._client = None
        discord_bot_manager._tree = None
        discord_bot_manager._task = None
        discord_bot_manager._last_error = None
        set_llm_client_override(None)
        event_bus.clear()
        set_db_path_override(None)
