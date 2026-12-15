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
    # Clean up Discord bot manager and Pomodoro manager state between tests
    from app.channels.discord.manager import discord_bot_manager
    from app.integrations.google.oauth import clear_pending_oauth_states
    from app.scheduler.pomodoro import pomodoro_manager
    discord_bot_manager._client = None
    discord_bot_manager._tree = None
    discord_bot_manager._task = None
    discord_bot_manager._last_error = None
    clear_pending_oauth_states()
    pomodoro_manager.reset()

    test_db = tmp_path / "test_wasat.db"
    set_db_path_override(test_db)
    event_bus.clear()
    set_llm_client_override(None)
    try:
        yield test_db
    finally:
        pomodoro_manager.reset()
        clear_pending_oauth_states()
        discord_bot_manager._client = None
        discord_bot_manager._tree = None
        discord_bot_manager._task = None
        discord_bot_manager._last_error = None
        set_llm_client_override(None)
        event_bus.clear()
        set_db_path_override(None)
