"""Idempotent M15H-1 migrations for reviews, cross-year goals, and investment snapshots."""

import aiosqlite

from app.core.schema_ddl_reviews import REVIEWS_SCHEMA_SQL


async def _get_table_columns(conn: aiosqlite.Connection, table: str) -> set[str]:
    cur = await conn.execute(f"PRAGMA table_info({table})")
    return {str(r["name"]) for r in await cur.fetchall()}


async def run_review_migrations(conn: aiosqlite.Connection) -> None:
    """Ensure M15H-1 tables, indexes, and monthly_reports optional columns exist."""
    await conn.executescript(REVIEWS_SCHEMA_SQL)

    mr_cols = await _get_table_columns(conn, "monthly_reports")
    for col_name, col_def in (
        ("reflection_json", "TEXT NULL"),
        ("persona_id", "INTEGER NULL"),
    ):
        if col_name not in mr_cols:
            await conn.execute(f"ALTER TABLE monthly_reports ADD COLUMN {col_name} {col_def}")

    for idx_sql in (
        "CREATE INDEX IF NOT EXISTS idx_review_goals_year_status ON review_goals(target_year, status)",
        "CREATE INDEX IF NOT EXISTS idx_ext_snapshots_month ON external_asset_snapshots(snapshot_month)",
    ):
        await conn.execute(idx_sql)
