"""Regression test for in-place SQLite upgrade from legacy v0.23.2 production schema."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from app.core.database import get_db_connection, init_db

_LEGACY_V0232_SQL = """
CREATE TABLE habits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    icon TEXT NOT NULL DEFAULT '✨',
    color TEXT NOT NULL DEFAULT '#22C55E',
    unit TEXT NOT NULL DEFAULT '次',
    target_per_day INTEGER NOT NULL DEFAULT 1,
    frequency_type TEXT NOT NULL DEFAULT 'daily',
    target_per_week INTEGER,
    end_date TEXT,
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE review_goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_year INTEGER NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'life',
    goal_type TEXT NOT NULL DEFAULT 'annual_goal',
    why_note TEXT NOT NULL DEFAULT '',
    check_in_date TEXT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    miss_reason TEXT NULL,
    reflection_note TEXT NOT NULL DEFAULT '',
    linked_schedule_id INTEGER NULL,
    linked_habit_id INTEGER NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

INSERT INTO habits (name, icon, unit, target_per_day)
VALUES ('每日閱讀《說理》', '📚', '頁', 25);

INSERT INTO review_goals (target_year, title, category, goal_type, status, linked_habit_id)
VALUES
    (2027, '考取目標證照', '工作與學習', 'annual_goal', 'active', NULL),
    (2027, '存緊急預備金', '財務理財', 'annual_goal', 'completed', NULL),
    (2027, '每日穩定閱讀', '自我成長', 'keep_practice', 'active', 1),
    (2027, '嘗試手作體驗', '生活與日常', 'monthly_experiment', 'active', NULL);
"""


@pytest.mark.asyncio
async def test_in_place_upgrade_from_legacy_v0232_schema(tmp_path: Path) -> None:
    """Calling init_db() twice on a pre-existing v0.23.2 DB must succeed, backfill, and index."""
    db_path = tmp_path / "legacy_prod_v0232.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(_LEGACY_V0232_SQL)
        conn.commit()
    finally:
        conn.close()

    # Run real init_db() twice to verify zero OperationalError and strict idempotency
    await init_db(db_path)
    await init_db(db_path)

    async with get_db_connection(db_path) as db:
        # 1) Verify habits legacy row preserved + new M15J columns added with safe defaults
        h_cols = {str(r["name"]) for r in await (await db.execute("PRAGMA table_info(habits)")).fetchall()}
        assert {"log_schema_hint", "total_target", "initial_progress", "completed_at"}.issubset(h_cols)
        h_row = await (await db.execute("SELECT name, log_schema_hint, initial_progress FROM habits")).fetchone()
        assert h_row is not None
        assert h_row["name"] == "每日閱讀《說理》"
        assert h_row["log_schema_hint"] == "general"
        assert float(h_row["initial_progress"]) == 0.0

        # 2) Verify review_goals legacy rows preserved + M15K 6x3 columns backfilled accurately
        g_cols = {str(r["name"]) for r in await (await db.execute("PRAGMA table_info(review_goals)")).fetchall()}
        assert {
            "parent_goal_id",
            "life_domain",
            "goal_nature",
            "progress_current",
            "progress_target",
            "adjustment_log_json",
        }.issubset(g_cols)

        g_rows = await (
            await db.execute(
                "SELECT title, parent_goal_id, life_domain, goal_nature, progress_current FROM review_goals ORDER BY id ASC"
            )
        ).fetchall()
        assert len(g_rows) == 4
        by_title = {str(r["title"]): dict(r) for r in g_rows}
        assert by_title["考取目標證照"]["life_domain"] == "career_study"
        assert by_title["考取目標證照"]["goal_nature"] == "milestone"
        assert by_title["存緊急預備金"]["life_domain"] == "finance_assets"
        assert by_title["存緊急預備金"]["progress_current"] == 1
        assert by_title["每日穩定閱讀"]["goal_nature"] == "habit"
        assert by_title["嘗試手作體驗"]["life_domain"] == "lifestyle_mind"
        assert by_title["嘗試手作體驗"]["goal_nature"] == "exploration"
        assert all(r["parent_goal_id"] is None for r in g_rows)

        # 3) Verify idx_review_goals_parent index exists after migration
        idx_rows = await (await db.execute("PRAGMA index_list(review_goals)")).fetchall()
        idx_names = {str(r["name"]) for r in idx_rows}
        assert "idx_review_goals_parent" in idx_names
        assert "idx_review_goals_year_status" in idx_names
