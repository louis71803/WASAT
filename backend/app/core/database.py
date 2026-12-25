"""Async SQLite connection management, WAL pragma configuration, and FTS5 schema init."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite

from app.core.config import get_settings
from app.core.schema_ddl import (
    DEFAULT_DESK_WHITELIST_KEYWORDS,
    DEFAULT_PROACTIVE_RULES,
    SCHEMA_SQL,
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
        if "frequency_type" not in hb_cols:
            await conn.execute("ALTER TABLE habits ADD COLUMN frequency_type TEXT NOT NULL DEFAULT 'daily'")
        if "target_per_week" not in hb_cols:
            await conn.execute("ALTER TABLE habits ADD COLUMN target_per_week INTEGER")

        pr_cur = await conn.execute("PRAGMA table_info(proactive_rules)")
        pr_cols = {str(r["name"]) for r in await pr_cur.fetchall()}
        desk_only_added = "desk_only" not in pr_cols
        cols_to_add = (
            ("trigger_type", "TEXT NOT NULL DEFAULT 'daily'"),
            ("interval_minutes", "INTEGER"),
            ("time_of_day", "TEXT"),
            ("day_of_week", "TEXT"),
            ("day_of_month", "INTEGER"),
            ("cron_expr", "TEXT"),
            ("prompt_hint", "TEXT NOT NULL DEFAULT ''"),
            ("enabled", "INTEGER NOT NULL DEFAULT 0"),
            ("desk_only", "INTEGER NOT NULL DEFAULT 0"),
            ("last_triggered_at", "TEXT"),
            ("updated_at", "TEXT NOT NULL DEFAULT (datetime('now'))"),
        )
        for col_name, col_def in cols_to_add:
            if col_name not in pr_cols:
                await conn.execute(f"ALTER TABLE proactive_rules ADD COLUMN {col_name} {col_def}")
        if desk_only_added:
            await conn.execute("UPDATE proactive_rules SET desk_only = 1 WHERE rule_type = 'hydration'")

        # M13B-1: Idempotent migrations for user_profile_facts and diary_entries
        up_cur = await conn.execute("PRAGMA table_info(user_profile_facts)")
        up_cols = {str(r["name"]) for r in await up_cur.fetchall()}
        for col_name, col_def in (
            ("fact_type", "TEXT NOT NULL DEFAULT 'fact'"),
            ("source", "TEXT NOT NULL DEFAULT 'user_explicit'"),
            ("confidence", "REAL NOT NULL DEFAULT 1.0"),
            ("status", "TEXT NOT NULL DEFAULT 'active'"),
            ("evidence_quote", "TEXT NULL"),
            ("expires_at", "TEXT NULL"),
        ):
            if col_name not in up_cols:
                await conn.execute(f"ALTER TABLE user_profile_facts ADD COLUMN {col_name} {col_def}")

        dy_cur = await conn.execute("PRAGMA table_info(diary_entries)")
        dy_cols = {str(r["name"]) for r in await dy_cur.fetchall()}
        for col_name, col_def in (
            ("agent_feedback", "TEXT NULL"),
            ("feedback_updated_at", "TEXT NULL"),
        ):
            if col_name not in dy_cols:
                await conn.execute(f"ALTER TABLE diary_entries ADD COLUMN {col_name} {col_def}")

        # Seed default proactive desk whitelist keywords if absent
        await conn.execute(
            """
            INSERT OR IGNORE INTO app_settings (key, value, is_secret, updated_at)
            VALUES ('proactive_desk_whitelist_keywords', ?, 0, datetime('now'))
            """,
            (DEFAULT_DESK_WHITELIST_KEYWORDS,),
        )

        # Seed 3 default disabled template rules when proactive_rules is empty
        cnt_cur = await conn.execute("SELECT COUNT(*) AS cnt FROM proactive_rules")
        cnt_row = await cnt_cur.fetchone()
        if cnt_row and int(cnt_row["cnt"]) == 0:
            await conn.executemany(
                """
                INSERT INTO proactive_rules (
                    name, rule_type, trigger_type, interval_minutes,
                    time_of_day, day_of_week, day_of_month, prompt_hint, desk_only,
                    enabled, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, datetime('now'), datetime('now'))
                """,
                DEFAULT_PROACTIVE_RULES,
            )

        # M15B-3: Idempotent one-time cleanup of the duplicate default 90m hydration rule
        mig_cur = await conn.execute(
            "SELECT value FROM app_settings WHERE key = 'migration_removed_default_hydration_rule'"
        )
        if await mig_cur.fetchone() is None:
            await conn.execute(
                """
                DELETE FROM proactive_rules
                WHERE rule_type = 'hydration'
                  AND interval_minutes = 90
                  AND name = '喝水與伸展提醒'
                """
            )
            await conn.execute(
                """
                INSERT INTO app_settings (key, value, is_secret, updated_at)
                VALUES ('migration_removed_default_hydration_rule', '1', 0, datetime('now'))
                """
            )

        # M12/M11B/M13A/M13B-1: Ensure indexes exist on migrated databases
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_ext_sync_provider_ext_id ON external_sync_links(provider, external_id)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_mem_emb_model_dim ON memory_embeddings(model_name, dimensions)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_mem_emb_conv ON memory_embeddings(conversation_id)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_notifications_status_created ON notifications(status, created_at)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_signals_processed_created ON interaction_signals(processed, created_at)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_forget_plans_status_expires ON forget_plans(status, expires_at)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_attachments_conv_msg ON message_attachments(conversation_id, message_id)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_attachments_cat_pin_exp ON message_attachments(file_category, is_pinned, expires_at)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_attachments_batch ON message_attachments(batch_group_id)"
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_msg_att_refs_msg ON message_attachment_refs(message_id)"
        )

        await conn.commit()
