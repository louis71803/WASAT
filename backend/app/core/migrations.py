"""Idempotent SQLite schema migrations and backfill routines for W.A.S.A.T."""

import aiosqlite

from app.core.l1_hygiene import relocate_persona_specific_l1_facts
from app.core.migrations_reviews import run_review_migrations
from app.core.schedule_categories import infer_schedule_category
from app.core.schema_ddl import (
    DEFAULT_DESK_WHITELIST_KEYWORDS,
    DEFAULT_PROACTIVE_RULES,
)
from app.core.schema_ddl_habits import run_habit_migrations


async def _get_columns(conn: aiosqlite.Connection, table: str) -> set[str]:
    cur = await conn.execute(f"PRAGMA table_info({table})")
    return {str(r["name"]) for r in await cur.fetchall()}


async def _add_columns_if_missing(
    conn: aiosqlite.Connection,
    table: str,
    columns: tuple[tuple[str, str], ...],
) -> set[str]:
    existing = await _get_columns(conn, table)
    added: set[str] = set()
    for col_name, col_def in columns:
        if col_name not in existing:
            await conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")
            added.add(col_name)
    return added


async def _resolve_default_persona_id(conn: aiosqlite.Connection) -> int:
    """Resolve backfill persona_id: active persona -> oldest persona -> fallback 1."""
    row = await (
        await conn.execute("SELECT id FROM personas WHERE is_active = 1 ORDER BY id ASC LIMIT 1")
    ).fetchone()
    if row:
        return int(row["id"])
    row = await (await conn.execute("SELECT id FROM personas ORDER BY id ASC LIMIT 1")).fetchone()
    return int(row["id"]) if row else 1


async def _migrate_multi_persona_tables(conn: aiosqlite.Connection) -> None:
    """M15D-1 idempotent lossless migration for personas, conversations, signals, and policies."""
    default_pid = await _resolve_default_persona_id(conn)

    await _add_columns_if_missing(conn, "personas", (("avatar_pack_id", "TEXT NULL"),))

    conv_added = await _add_columns_if_missing(conn, "conversations", (("persona_id", "INTEGER NULL"),))
    if "persona_id" in conv_added:
        await conn.execute(
            """
            UPDATE conversations
            SET persona_id = ?
            WHERE persona_id IS NULL AND channel = 'main' AND is_archived = 0
            """,
            (default_pid,),
        )

    sig_added = await _add_columns_if_missing(conn, "interaction_signals", (("persona_id", "INTEGER NULL"),))
    if "persona_id" in sig_added:
        await conn.execute(
            """
            UPDATE interaction_signals
            SET persona_id = ?
            WHERE persona_id IS NULL AND processed = 0
            """,
            (default_pid,),
        )

    pol_cols = await _get_columns(conn, "relationship_policies")
    if "persona_id" not in pol_cols:
        await conn.execute(
            """
            CREATE TABLE relationship_policies_new (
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
            )
            """
        )
        await conn.execute(
            """
            INSERT INTO relationship_policies_new (
                id, persona_id, policy_key, category, instruction,
                source, confidence, active, updated_at
            )
            SELECT id, ?, policy_key, category, instruction,
                   source, confidence, active, updated_at
            FROM relationship_policies
            """,
            (default_pid,),
        )
        await conn.execute("DROP TABLE relationship_policies")
        await conn.execute("ALTER TABLE relationship_policies_new RENAME TO relationship_policies")


async def run_migrations(conn: aiosqlite.Connection) -> None:
    """Run all idempotent column migrations, seed defaults, and ensure indexes."""
    await _add_columns_if_missing(
        conn,
        "conversations",
        (
            ("is_archived", "INTEGER NOT NULL DEFAULT 0"),
            ("is_pinned", "INTEGER NOT NULL DEFAULT 0"),
        ),
    )
    await _add_columns_if_missing(
        conn, "transaction_drafts", (("tags_json", "TEXT NOT NULL DEFAULT '[]'"),)
    )
    await _add_columns_if_missing(
        conn,
        "habits",
        (
            ("end_date", "TEXT"),
            ("frequency_type", "TEXT NOT NULL DEFAULT 'daily'"),
            ("target_per_week", "INTEGER"),
        ),
    )

    pr_added = await _add_columns_if_missing(
        conn,
        "proactive_rules",
        (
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
        ),
    )
    if "desk_only" in pr_added:
        await conn.execute("UPDATE proactive_rules SET desk_only = 1 WHERE rule_type = 'hydration'")

    await _add_columns_if_missing(
        conn,
        "user_profile_facts",
        (
            ("fact_type", "TEXT NOT NULL DEFAULT 'fact'"),
            ("source", "TEXT NOT NULL DEFAULT 'user_explicit'"),
            ("confidence", "REAL NOT NULL DEFAULT 1.0"),
            ("status", "TEXT NOT NULL DEFAULT 'active'"),
            ("evidence_quote", "TEXT NULL"),
            ("expires_at", "TEXT NULL"),
        ),
    )
    await _add_columns_if_missing(
        conn,
        "diary_entries",
        (
            ("agent_feedback", "TEXT NULL"),
            ("feedback_updated_at", "TEXT NULL"),
        ),
    )

    await _migrate_multi_persona_tables(conn)
    await run_review_migrations(conn)
    await run_habit_migrations(conn)

    await conn.execute(
        """
        INSERT OR IGNORE INTO app_settings (key, value, is_secret, updated_at)
        VALUES ('proactive_desk_whitelist_keywords', ?, 0, datetime('now'))
        """,
        (DEFAULT_DESK_WHITELIST_KEYWORDS,),
    )

    cnt_row = await (await conn.execute("SELECT COUNT(*) AS cnt FROM proactive_rules")).fetchone()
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

    for idx_sql in (
        "CREATE INDEX IF NOT EXISTS idx_ext_sync_provider_ext_id ON external_sync_links(provider, external_id)",
        "CREATE INDEX IF NOT EXISTS idx_mem_emb_model_dim ON memory_embeddings(model_name, dimensions)",
        "CREATE INDEX IF NOT EXISTS idx_mem_emb_conv ON memory_embeddings(conversation_id)",
        "CREATE INDEX IF NOT EXISTS idx_notifications_status_created ON notifications(status, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_signals_processed_created ON interaction_signals(processed, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_signals_persona_processed ON interaction_signals(persona_id, processed, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_forget_plans_status_expires ON forget_plans(status, expires_at)",
        "CREATE INDEX IF NOT EXISTS idx_attachments_conv_msg ON message_attachments(conversation_id, message_id)",
        "CREATE INDEX IF NOT EXISTS idx_attachments_cat_pin_exp ON message_attachments(file_category, is_pinned, expires_at)",
        "CREATE INDEX IF NOT EXISTS idx_attachments_batch ON message_attachments(batch_group_id)",
        "CREATE INDEX IF NOT EXISTS idx_msg_att_refs_msg ON message_attachment_refs(message_id)",
        "CREATE INDEX IF NOT EXISTS idx_conversations_channel_persona ON conversations(channel, persona_id, is_archived)",
        "CREATE INDEX IF NOT EXISTS idx_rel_policies_persona_active ON relationship_policies(persona_id, active)",
        "CREATE INDEX IF NOT EXISTS idx_open_loops_status_after ON open_loops(status, follow_up_after)",
        "CREATE INDEX IF NOT EXISTS idx_persona_lore_persona_enabled ON persona_lore_entries(persona_id, enabled)",
        "CREATE INDEX IF NOT EXISTS idx_interest_seeds_score_ready ON interest_seeds(muted, affinity_score, ready_after)",
        "CREATE INDEX IF NOT EXISTS idx_shared_topics_topic_shared ON shared_topics(topic, shared_at)",
        "CREATE INDEX IF NOT EXISTS idx_msg_sticker_refs_msg ON message_sticker_refs(message_id)",
    ):
        await conn.execute(idx_sql)

    hygiene_cur = await conn.execute(
        "SELECT value FROM app_settings WHERE key = 'migration_l1_persona_hygiene_v1'"
    )
    if await hygiene_cur.fetchone() is None:
        fact_cnt_row = await (await conn.execute("SELECT COUNT(*) AS cnt FROM user_profile_facts")).fetchone()
        if fact_cnt_row and int(fact_cnt_row["cnt"]) > 0:
            await relocate_persona_specific_l1_facts(conn)
            await conn.execute(
                """
                INSERT INTO app_settings (key, value, is_secret, updated_at)
                VALUES ('migration_l1_persona_hygiene_v1', '1', 0, datetime('now'))
                """
            )

    cat_mig_cur = await conn.execute(
        "SELECT value FROM app_settings WHERE key = 'migration_categorize_general_schedules_v1'"
    )
    if await cat_mig_cur.fetchone() is None:
        sched_cur = await conn.execute(
            """
            SELECT id, title, description, category
            FROM schedule_items
            WHERE LOWER(COALESCE(category, '')) IN ('', 'general')
            """
        )
        updates: list[tuple[str, int]] = []
        for row in await sched_cur.fetchall():
            inferred = infer_schedule_category(
                str(row["title"] or ""),
                str(row["description"] or ""),
                str(row["category"] or ""),
            )
            if inferred != "general":
                updates.append((inferred, int(row["id"])))
        if updates:
            await conn.executemany(
                "UPDATE schedule_items SET category = ? WHERE id = ?",
                updates,
            )
        await conn.execute(
            """
            INSERT INTO app_settings (key, value, is_secret, updated_at)
            VALUES ('migration_categorize_general_schedules_v1', '1', 0, datetime('now'))
            """
        )
