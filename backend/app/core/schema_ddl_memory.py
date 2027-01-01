"""Five-layer memory, diary, monthly reports, notifications, and attachments SQLite DDL."""

DEFAULT_DESK_WHITELIST_KEYWORDS = "寫程式,讀書,辦公,自習,coding,study,work,focus"

COMPANION_SCHEMA_SQL = """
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
    reflection_json TEXT NULL,
    persona_id INTEGER NULL,
    generated_at TEXT NOT NULL DEFAULT (datetime('now')),
    pushed_at TEXT
);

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

MEMORY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS memory_briefs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brief_md TEXT NOT NULL,
    watermark_message_id INTEGER NOT NULL DEFAULT 0,
    signals_processed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS people_entities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    aliases_json TEXT NOT NULL DEFAULT '[]',
    relationship TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'auto_inferred',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS relationship_policies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    persona_id INTEGER NOT NULL DEFAULT 1,
    policy_key TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'style',
    instruction TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'auto_inferred',
    confidence REAL NOT NULL DEFAULT 0.7,
    active INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(persona_id, policy_key)
);

CREATE TABLE IF NOT EXISTS interaction_signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_type TEXT NOT NULL,
    message_id INTEGER NULL,
    discord_message_id TEXT NULL,
    persona_id INTEGER NULL,
    signal_value TEXT NOT NULL,
    context_snippet TEXT NOT NULL DEFAULT '',
    processed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_signals_processed_created
ON interaction_signals(processed, created_at);

CREATE TABLE IF NOT EXISTS forgotten_tombstones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_hash TEXT NOT NULL UNIQUE,
    keyword_hashes_json TEXT NOT NULL DEFAULT '[]',
    scope_summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS forget_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_token TEXT NOT NULL UNIQUE,
    topic_hash TEXT NOT NULL,
    keyword_hashes_json TEXT NOT NULL DEFAULT '[]',
    target_payload_json TEXT NOT NULL,
    scope_summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    expires_at TEXT NOT NULL,
    executed_at TEXT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_forget_plans_status_expires
ON forget_plans(status, expires_at);
"""

ATTACHMENTS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS message_attachments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NULL,
    message_id INTEGER NULL,
    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    kind TEXT NOT NULL,
    file_category TEXT NOT NULL DEFAULT 'other',
    file_size INTEGER NOT NULL DEFAULT 0,
    storage_path TEXT NOT NULL,
    batch_group_id TEXT NULL,
    chunk_index INTEGER NULL,
    chunk_total INTEGER NULL,
    page_range TEXT NULL,
    extracted_text TEXT NULL,
    is_pinned INTEGER NOT NULL DEFAULT 0,
    pin_reason TEXT NULL,
    expires_at TEXT NOT NULL,
    file_deleted_at TEXT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_attachments_conv_msg
ON message_attachments(conversation_id, message_id);

CREATE INDEX IF NOT EXISTS idx_attachments_cat_pin_exp
ON message_attachments(file_category, is_pinned, expires_at);

CREATE INDEX IF NOT EXISTS idx_attachments_batch
ON message_attachments(batch_group_id);

CREATE TABLE IF NOT EXISTS message_attachment_refs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL,
    attachment_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(message_id, attachment_id)
);

CREATE INDEX IF NOT EXISTS idx_msg_att_refs_msg
ON message_attachment_refs(message_id);
"""
