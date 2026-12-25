"""Async SQLite connection management, WAL pragma configuration, and FTS5 schema init."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite

from app.core.config import get_settings
from app.core.migrations import run_migrations
from app.core.schema_ddl import SCHEMA_SQL

_db_path_override: Path | None = None


def set_db_path_override(path: Path | None) -> None:
    """Override the database path (used by tests to isolate SQLite files)."""
    global _db_path_override
    _db_path_override = path


def get_active_db_path() -> Path:
    """Return the active SQLite database file path."""
    if _db_path_override is not None:
        return _db_path_override
    return get_settings().resolved_db_path


async def _apply_pragmas(conn: aiosqlite.Connection) -> None:
    """Apply mandatory SQLite PRAGMAs for concurrency and integrity."""
    await conn.execute("PRAGMA journal_mode=WAL;")
    await conn.execute("PRAGMA foreign_keys=ON;")
    await conn.execute("PRAGMA busy_timeout=5000;")


@asynccontextmanager
async def get_db_connection(db_path: Path | None = None) -> AsyncIterator[aiosqlite.Connection]:
    """Open an async SQLite connection with WAL, foreign_keys, and Row factory enabled."""
    target_path = db_path or get_active_db_path()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(target_path) as conn:
        conn.row_factory = aiosqlite.Row
        await _apply_pragmas(conn)
        yield conn


async def get_db() -> AsyncIterator[aiosqlite.Connection]:
    """FastAPI dependency yielding an initialized aiosqlite Connection."""
    async with get_db_connection() as conn:
        yield conn


async def init_db(db_path: Path | None = None) -> None:
    """Initialize SQLite WAL mode, create tables/triggers, and run idempotent migrations."""
    async with get_db_connection(db_path) as conn:
        await conn.executescript(SCHEMA_SQL)
        await run_migrations(conn)
        await conn.commit()
