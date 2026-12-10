"""Shared pytest fixtures isolating SQLite database and EventBus per test."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from app.core.database import set_db_path_override
from app.core.events import event_bus


@pytest.fixture(autouse=True)
def isolated_test_env(tmp_path: Path) -> Iterator[Path]:
    """Redirect SQLite DB and secret key generation to a temporary directory per test."""
    test_db = tmp_path / "test_wasat.db"
    set_db_path_override(test_db)
    event_bus.clear()
    try:
        yield test_db
    finally:
        event_bus.clear()
        set_db_path_override(None)
