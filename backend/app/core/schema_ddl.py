"""Database schema and migrations DDL for SQLite state core."""

from app.core.schema_ddl_memory import (
    ATTACHMENTS_SCHEMA_SQL,
    DEFAULT_DESK_WHITELIST_KEYWORDS,
    MEMORY_SCHEMA_SQL,
)

_BASE_SCHEMA_SQL = """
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
    fact_type TEXT NOT NULL DEFAULT 'fact',
    source TEXT NOT NULL DEFAULT 'user_explicit',
    confidence REAL NOT NULL DEFAULT 1.0,
    status TEXT NOT NULL DEFAULT 'active',
    evidence_quote TEXT NULL,
    expires_at TEXT NULL,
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
    frequency_type TEXT NOT NULL DEFAULT 'daily',
    target_per_week INTEGER,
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
    desk_only INTEGER NOT NULL DEFAULT 0,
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

CREATE INDEX IF NOT EXISTS idx_ext_sync_provider_ext_id
ON external_sync_links(provider, external_id);

CREATE TABLE IF NOT EXISTS diary_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    mood TEXT NOT NULL DEFAULT 'neutral',
    content TEXT NOT NULL,
    tags_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT 'manual',
    agent_feedback TEXT NULL,
    feedback_updated_at TEXT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE VIRTUAL TABLE IF NOT EXISTS diary_fts USING fts5(
    content,
    title,
    content='diary_entries',
    content_rowid='id',
    tokenize='trigram'
);

CREATE TRIGGER IF NOT EXISTS diary_ai AFTER INSERT ON diary_entries BEGIN
    INSERT INTO diary_fts(rowid, content, title) VALUES (new.id, new.content, new.title);
END;

CREATE TRIGGER IF NOT EXISTS diary_ad AFTER DELETE ON diary_entries BEGIN
    INSERT INTO diary_fts(diary_fts, rowid, content, title)
    VALUES ('delete', old.id, old.content, old.title);
END;

CREATE TRIGGER IF NOT EXISTS diary_au AFTER UPDATE ON diary_entries BEGIN
    INSERT INTO diary_fts(diary_fts, rowid, content, title)
    VALUES ('delete', old.id, old.content, old.title);
    INSERT INTO diary_fts(rowid, content, title) VALUES (new.id, new.content, new.title);
END;

CREATE TABLE IF NOT EXISTS monthly_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_month TEXT NOT NULL UNIQUE,
    metrics_json TEXT NOT NULL DEFAULT '{}',
    summary_md TEXT NOT NULL DEFAULT '',
    generated_at TEXT NOT NULL DEFAULT (datetime('now')),
    pushed_at TEXT
);

CREATE TABLE IF NOT EXISTS memory_embeddings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,
    source_id INTEGER NOT NULL,
    conversation_id INTEGER NULL,
    content_preview TEXT NOT NULL,
    model_name TEXT NOT NULL,
    dimensions INTEGER NOT NULL,
    embedding_blob BLOB NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(source_type, source_id)
);

CREATE INDEX IF NOT EXISTS idx_mem_emb_model_dim
ON memory_embeddings(model_name, dimensions);

CREATE INDEX IF NOT EXISTS idx_mem_emb_conv
ON memory_embeddings(conversation_id);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,
    source_id INTEGER NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    avatar_mood TEXT NOT NULL DEFAULT 'happy',
    status TEXT NOT NULL DEFAULT 'pending',
    ack_channel TEXT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NULL,
    responded_at TEXT NULL
);

CREATE INDEX IF NOT EXISTS idx_notifications_status_created
ON notifications(status, created_at);
"""

SCHEMA_SQL = _BASE_SCHEMA_SQL + "\n" + MEMORY_SCHEMA_SQL + "\n" + ATTACHMENTS_SCHEMA_SQL

DEFAULT_PROACTIVE_RULES: tuple[
    tuple[str, str, str, int | None, str | None, str | None, int | None, str, int],
    ...,
] = (
    ("喝水與伸展提醒", "hydration", "interval", 90, None, None, None, "溫馨提醒主人喝杯水、伸展一下。", 1),
    ("午後近況與排程關懷", "checkin", "daily", None, "15:00", None, None, "關心下午步調，順帶提醒待辦與習慣。", 0),
    ("睡前記帳與習慣回顧", "finance_review", "daily", None, "21:30", None, None, "陪伴主人回顧今日收支與打卡並道晚安。", 0),
    ("每週生活與習慣回顧", "weekly_review", "weekly", None, "20:30", "sun", None, "溫和總結本週習慣達成與生活亮點。", 0),
)

__all__ = ["ATTACHMENTS_SCHEMA_SQL", "DEFAULT_DESK_WHITELIST_KEYWORDS", "DEFAULT_PROACTIVE_RULES", "MEMORY_SCHEMA_SQL", "SCHEMA_SQL"]
