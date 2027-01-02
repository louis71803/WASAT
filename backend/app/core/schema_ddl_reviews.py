"""Annual/monthly review, cross-year goals, and multi-account investment SQLite DDL."""

REVIEWS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS annual_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    review_year INTEGER NOT NULL UNIQUE,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    persona_id INTEGER NULL,
    stats_json TEXT NOT NULL DEFAULT '{}',
    ai_summary_json TEXT NOT NULL DEFAULT '{}',
    companion_letter TEXT NOT NULL DEFAULT '',
    reflection_synthesis_md TEXT NOT NULL DEFAULT '',
    generated_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS annual_review_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    review_id INTEGER NOT NULL,
    question_id TEXT NOT NULL,
    answer_md TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(review_id, question_id)
);

CREATE TABLE IF NOT EXISTS review_goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_year INTEGER NOT NULL,
    parent_goal_id INTEGER NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'life',
    life_domain TEXT NOT NULL DEFAULT 'self_growth',
    goal_type TEXT NOT NULL DEFAULT 'annual_goal',
    goal_nature TEXT NOT NULL DEFAULT 'milestone',
    why_note TEXT NOT NULL DEFAULT '',
    check_in_date TEXT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    miss_reason TEXT NULL,
    reflection_note TEXT NOT NULL DEFAULT '',
    progress_current INTEGER NOT NULL DEFAULT 0,
    progress_target INTEGER NOT NULL DEFAULT 1,
    adjustment_log_json TEXT NOT NULL DEFAULT '[]',
    linked_schedule_id INTEGER NULL,
    linked_habit_id INTEGER NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_review_goals_year_status
ON review_goals(target_year, status);

CREATE INDEX IF NOT EXISTS idx_review_goals_parent
ON review_goals(parent_goal_id);

CREATE TABLE IF NOT EXISTS investment_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT 'TWD',
    firefly_account_id TEXT NULL,
    firefly_account_name TEXT NULL,
    firefly_account_type TEXT NOT NULL DEFAULT 'none',
    included_in_firefly_net_worth INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS external_asset_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    snapshot_month TEXT NOT NULL,
    market_value TEXT NOT NULL,
    cost_basis_override TEXT NULL,
    note TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(account_id, snapshot_month)
);

CREATE INDEX IF NOT EXISTS idx_ext_snapshots_month
ON external_asset_snapshots(snapshot_month);

CREATE TABLE IF NOT EXISTS weekly_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_id TEXT NOT NULL UNIQUE,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    persona_id INTEGER NULL,
    stats_json TEXT NOT NULL DEFAULT '{}',
    triage_json TEXT NOT NULL DEFAULT '[]',
    goal_proposals_json TEXT NOT NULL DEFAULT '[]',
    next_week_preview_json TEXT NOT NULL DEFAULT '[]',
    companion_summary TEXT NOT NULL DEFAULT '',
    user_reflection TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_weekly_reviews_week_id
ON weekly_reviews(week_id);
"""

__all__ = ["REVIEWS_SCHEMA_SQL"]
