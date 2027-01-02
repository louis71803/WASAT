"""SQLite DDL and idempotent migrations for habit_entries and finite-target habit metadata."""

import aiosqlite

HABIT_ENTRIES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS habit_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    habit_id INTEGER NOT NULL,
    habit_log_id INTEGER NULL,
    log_date TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 1,
    summary TEXT NOT NULL DEFAULT '',
    content_md TEXT NOT NULL DEFAULT '',
    metrics_json TEXT NOT NULL DEFAULT '{}',
    tags_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT 'web',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_habit_entries_habit_date
ON habit_entries(habit_id, log_date);

CREATE INDEX IF NOT EXISTS idx_habit_entries_log_id
ON habit_entries(habit_log_id);
"""

_HABIT_NEW_COLUMNS: tuple[tuple[str, str], ...] = (
    ("log_schema_hint", "TEXT NOT NULL DEFAULT 'general'"),
    ("total_target", "REAL NULL"),
    ("initial_progress", "REAL NOT NULL DEFAULT 0"),
    ("completed_at", "TEXT NULL"),
)


async def run_habit_migrations(conn: aiosqlite.Connection) -> None:
    """Ensure habit_entries table/indexes and finite-target columns on habits exist idempotently."""
    await conn.executescript(HABIT_ENTRIES_SCHEMA_SQL)
    cur = await conn.execute("PRAGMA table_info(habits)")
    existing_cols = {str(r["name"]) for r in await cur.fetchall()}
    for col_name, col_def in _HABIT_NEW_COLUMNS:
        if col_name not in existing_cols:
            await conn.execute(f"ALTER TABLE habits ADD COLUMN {col_name} {col_def}")


__all__ = ["HABIT_ENTRIES_SCHEMA_SQL", "run_habit_migrations"]
