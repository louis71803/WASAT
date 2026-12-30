"""Phase 4 living companion SQLite DDL: open_loops, persona_runtime_state, and persona_lore_entries."""

LIVING_COMPANION_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS open_loops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    context_note TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'life',
    status TEXT NOT NULL DEFAULT 'open',
    follow_up_after TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    origin_persona_id INTEGER NULL,
    follow_up_count INTEGER NOT NULL DEFAULT 0,
    last_followed_up_at TEXT NULL,
    resolution_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_open_loops_status_after
ON open_loops(status, follow_up_after);

CREATE TABLE IF NOT EXISTS persona_runtime_state (
    persona_id INTEGER PRIMARY KEY,
    mood_tag TEXT NOT NULL DEFAULT 'neutral',
    mood_summary TEXT NOT NULL DEFAULT '',
    intensity INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'system',
    expires_at TEXT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS persona_lore_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    persona_id INTEGER NULL,
    title TEXT NOT NULL,
    triggers_json TEXT NOT NULL DEFAULT '[]',
    time_slot TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 5,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_persona_lore_persona_enabled
ON persona_lore_entries(persona_id, enabled);

CREATE TABLE IF NOT EXISTS interest_seeds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL UNIQUE,
    affinity_score REAL NOT NULL DEFAULT 3.5,
    mention_count INTEGER NOT NULL DEFAULT 1,
    source_hint TEXT NOT NULL DEFAULT '',
    ready_after TEXT NOT NULL,
    cooldown_until TEXT NULL,
    source TEXT NOT NULL DEFAULT 'auto_inferred',
    muted INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_interest_seeds_score_ready
ON interest_seeds(muted, affinity_score, ready_after);

CREATE TABLE IF NOT EXISTS shared_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url_hash TEXT NOT NULL UNIQUE,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    topic TEXT NOT NULL,
    persona_id INTEGER NULL,
    notification_id INTEGER NULL,
    message_id INTEGER NULL,
    feedback_score INTEGER NOT NULL DEFAULT 0,
    feedback_settled INTEGER NOT NULL DEFAULT 0,
    shared_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_shared_topics_topic_shared
ON shared_topics(topic, shared_at);

CREATE TABLE IF NOT EXISTS sticker_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    storage_path TEXT NOT NULL UNIQUE,
    tags_json TEXT NOT NULL DEFAULT '[]',
    moods_json TEXT NOT NULL DEFAULT '[]',
    origin_attachment_id INTEGER NULL,
    use_count INTEGER NOT NULL DEFAULT 0,
    last_used_at TEXT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS message_sticker_refs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL UNIQUE,
    sticker_id INTEGER NULL,
    source TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL,
    mime_type TEXT NOT NULL DEFAULT 'image/webp',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_msg_sticker_refs_msg
ON message_sticker_refs(message_id);
"""

__all__ = ["LIVING_COMPANION_SCHEMA_SQL"]
