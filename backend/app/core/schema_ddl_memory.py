"""M13B five-layer memory and implicit feedback SQLite DDL."""

DEFAULT_DESK_WHITELIST_KEYWORDS = "寫程式,讀書,辦公,自習,coding,study,work,focus"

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
    policy_key TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'style',
    instruction TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'auto_inferred',
    confidence REAL NOT NULL DEFAULT 0.7,
    active INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS interaction_signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_type TEXT NOT NULL,
    message_id INTEGER NULL,
    discord_message_id TEXT NULL,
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
