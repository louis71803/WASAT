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
"""

__all__ = ["LIVING_COMPANION_SCHEMA_SQL"]
