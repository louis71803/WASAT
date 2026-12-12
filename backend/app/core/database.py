"""Async SQLite connection management, WAL pragma configuration, and FTS5 schema init."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite

from app.core.config import get_settings

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    is_secret INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS llm_providers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    provider_mode TEXT NOT NULL DEFAULT 'openai_compatible',
    base_url TEXT NOT NULL DEFAULT 'https://api.openai.com/v1',
    api_key_encrypted TEXT NOT NULL DEFAULT '',
    default_model TEXT NOT NULL DEFAULT 'gpt-4o-mini',
    cached_models_json TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS personas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    content_md TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'web',
    is_archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    tool_calls_json TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
    content,
    content='messages',
    content_rowid='id',
    tokenize='trigram'
);

CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON messages BEGIN
    INSERT INTO messages_fts(rowid, content) VALUES (new.id, new.content);
END;

CREATE TRIGGER IF NOT EXISTS messages_ad AFTER DELETE ON messages BEGIN
    INSERT INTO messages_fts(messages_fts, rowid, content)
    VALUES ('delete', old.id, old.content);
END;

CREATE TRIGGER IF NOT EXISTS messages_au AFTER UPDATE ON messages BEGIN
    INSERT INTO messages_fts(messages_fts, rowid, content)
    VALUES ('delete', old.id, old.content);
    INSERT INTO messages_fts(rowid, content) VALUES (new.id, new.content);
END;

CREATE TABLE IF NOT EXISTS user_profile_facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    fact_key TEXT NOT NULL,
    fact_value TEXT NOT NULL,
    previous_value TEXT,
    source_message_id INTEGER,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(category, fact_key)
);

CREATE TABLE IF NOT EXISTS schedule_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL DEFAULT 'schedule',
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'general',
    start_at TEXT,
    end_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    remind_at TEXT,
    max_delay_hours INTEGER NOT NULL DEFAULT 2,
    notified_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS pomodoro_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_title TEXT NOT NULL,
    duration_sec INTEGER NOT NULL,
    elapsed_sec INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'running',
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at TEXT
);

CREATE TABLE IF NOT EXISTS transaction_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER,
    title TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'TWD',
    tx_type TEXT NOT NULL DEFAULT 'withdrawal',
    source_name TEXT NOT NULL DEFAULT 'Cash',
    destination_name TEXT NOT NULL DEFAULT 'Expense',
    category TEXT NOT NULL DEFAULT '其他',
    tx_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    firefly_tx_id TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS habits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    icon TEXT NOT NULL DEFAULT '✨',
    color TEXT NOT NULL DEFAULT '#22C55E',
    unit TEXT NOT NULL DEFAULT '次',
    target_per_day INTEGER NOT NULL DEFAULT 1,
    end_date TEXT,
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS habit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    habit_id INTEGER NOT NULL,
    log_date TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 1,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_habit_logs_habit_date
ON habit_logs(habit_id, log_date);

CREATE TABLE IF NOT EXISTS proactive_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    rule_type TEXT NOT NULL DEFAULT 'custom',
    trigger_type TEXT NOT NULL DEFAULT 'daily',
    interval_minutes INTEGER,
    time_of_day TEXT,
    day_of_week TEXT,
    day_of_month INTEGER,
    cron_expr TEXT,
    prompt_hint TEXT NOT NULL DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 0,
    last_triggered_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS external_sync_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL DEFAULT 'schedule_item',
    local_item_id INTEGER NOT NULL,
    provider TEXT NOT NULL,
    external_id TEXT NOT NULL,
    external_etag TEXT NULL,
    last_synced_at TEXT NOT NULL,
    UNIQUE(entity_type, local_item_id, provider)
);
"""

DEFAULT_PROACTIVE_RULES: tuple[tuple[str, str, str, int | None, str | None, str | None, int | None, str], ...] = (
    ("喝水與伸展提醒", "hydration", "interval", 90, None, None, None, "溫馨提醒主人喝杯水、伸展一下。"),
    ("午後近況與排程關懷", "checkin", "daily", None, "15:00", None, None, "關心下午步調，順帶提醒待辦與習慣。"),
    ("睡前記帳與習慣回顧", "finance_review", "daily", None, "21:30", None, None, "陪伴主人回顧今日收支與打卡並道晚安。"),
    ("每週生活與習慣回顧", "weekly_review", "weekly", None, "20:30", "sun", None, "溫和總結本週習慣達成與生活亮點。"),
)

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
    """Initialize SQLite WAL mode, create Phase 1 tables/triggers, and run safe migrations."""
    async with get_db_connection(db_path) as conn:
        await conn.executescript(SCHEMA_SQL)
        cur = await conn.execute("PRAGMA table_info(conversations)")
        cols = {str(r["name"]) for r in await cur.fetchall()}
        if "is_archived" not in cols:
            await conn.execute(
                "ALTER TABLE conversations ADD COLUMN is_archived INTEGER NOT NULL DEFAULT 0"
            )

        td_cur = await conn.execute("PRAGMA table_info(transaction_drafts)")
        td_cols = {str(r["name"]) for r in await td_cur.fetchall()}
        if "tags_json" not in td_cols:
            await conn.execute(
                "ALTER TABLE transaction_drafts ADD COLUMN tags_json TEXT NOT NULL DEFAULT '[]'"
            )

        hb_cur = await conn.execute("PRAGMA table_info(habits)")
        hb_cols = {str(r["name"]) for r in await hb_cur.fetchall()}
        if "end_date" not in hb_cols:
            await conn.execute("ALTER TABLE habits ADD COLUMN end_date TEXT")

        pr_cur = await conn.execute("PRAGMA table_info(proactive_rules)")
        pr_cols = {str(r["name"]) for r in await pr_cur.fetchall()}
        cols_to_add = (
            ("trigger_type", "TEXT NOT NULL DEFAULT 'daily'"),
            ("interval_minutes", "INTEGER"),
            ("time_of_day", "TEXT"),
            ("day_of_week", "TEXT"),
            ("day_of_month", "INTEGER"),
            ("cron_expr", "TEXT"),
            ("prompt_hint", "TEXT NOT NULL DEFAULT ''"),
            ("enabled", "INTEGER NOT NULL DEFAULT 0"),
            ("last_triggered_at", "TEXT"),
            ("updated_at", "TEXT NOT NULL DEFAULT (datetime('now'))"),
        )
        for col_name, col_def in cols_to_add:
            if col_name not in pr_cols:
                await conn.execute(f"ALTER TABLE proactive_rules ADD COLUMN {col_name} {col_def}")

        # Seed 4 default disabled template rules when proactive_rules is empty
        cnt_cur = await conn.execute("SELECT COUNT(*) AS cnt FROM proactive_rules")
        cnt_row = await cnt_cur.fetchone()
        if cnt_row and int(cnt_row["cnt"]) == 0:
            await conn.executemany(
                """
                INSERT INTO proactive_rules (
                    name, rule_type, trigger_type, interval_minutes,
                    time_of_day, day_of_week, day_of_month, prompt_hint,
                    enabled, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, datetime('now'), datetime('now'))
                """,
                DEFAULT_PROACTIVE_RULES,
            )

        await conn.commit()
