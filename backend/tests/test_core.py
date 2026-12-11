"""Tests for SQLite WAL/FTS5 initialization, Fernet encryption/masking, and EventBus."""

from pathlib import Path

import pytest
from app.core.database import get_db_connection, init_db
from app.core.events import (
    AgentNotificationEvent,
    EventBus,
    PomodoroUpdatedEvent,
    ReminderTriggeredEvent,
    TransactionRecordedEvent,
)
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    is_masked_secret,
    mask_secret,
)

EXPECTED_TABLES = {
    "app_settings",
    "llm_providers",
    "personas",
    "conversations",
    "messages",
    "messages_fts",
    "user_profile_facts",
    "schedule_items",
    "pomodoro_sessions",
    "transaction_drafts",
}


@pytest.mark.asyncio
async def test_database_wal_tables_and_fts5_triggers(isolated_test_env: Path) -> None:
    """Verify WAL mode, foreign keys, all 3.1 tables, and FTS5 sync triggers."""
    await init_db(isolated_test_env)

    async with get_db_connection(isolated_test_env) as db:
        cursor = await db.execute("PRAGMA journal_mode;")
        journal_row = await cursor.fetchone()
        assert journal_row is not None
        assert str(journal_row[0]).lower() == "wal"

        fk_cursor = await db.execute("PRAGMA foreign_keys;")
        fk_row = await fk_cursor.fetchone()
        assert fk_row is not None
        assert int(fk_row[0]) == 1

        tbl_cursor = await db.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
        )
        tables = {row["name"] for row in await tbl_cursor.fetchall()}
        assert EXPECTED_TABLES.issubset(tables)

        await db.execute(
            "INSERT INTO conversations (id, title, channel) VALUES (1, 'Test Chat', 'web')"
        )
        await db.execute(
            """
            INSERT INTO messages (id, conversation_id, role, content)
            VALUES (10, 1, 'user', '今天晚餐吃了豚骨拉麵 280 元')
            """
        )
        await db.commit()

        fts_cursor = await db.execute(
            "SELECT rowid, content FROM messages_fts WHERE messages_fts MATCH '豚骨拉麵'"
        )
        fts_rows = await fts_cursor.fetchall()
        assert len(fts_rows) == 1
        assert fts_rows[0]["rowid"] == 10

        await db.execute("UPDATE messages SET content = '改吃牛肉麵 220 元' WHERE id = 10")
        await db.commit()

        updated_cursor = await db.execute(
            "SELECT rowid FROM messages_fts WHERE messages_fts MATCH '牛肉麵'"
        )
        assert len(await updated_cursor.fetchall()) == 1

        await db.execute("DELETE FROM messages WHERE id = 10")
        await db.commit()

        deleted_cursor = await db.execute(
            "SELECT rowid FROM messages_fts WHERE messages_fts MATCH '牛肉麵'"
        )
        assert len(await deleted_cursor.fetchall()) == 0


def test_fernet_encryption_and_secret_masking() -> None:
    """Verify Fernet round-trip encryption and sk-****1234 secret masking."""
    raw_key = "sk-proj-abcdef1234567890xyz9876"
    cipher = encrypt_secret(raw_key)
    assert cipher != raw_key
    assert decrypt_secret(cipher) == raw_key
    assert decrypt_secret("invalid-cipher-token") == ""

    masked = mask_secret(raw_key)
    assert masked == "sk-****9876"
    assert is_masked_secret(masked) is True
    assert is_masked_secret(raw_key) is False
    assert mask_secret("short") == "****"
    assert mask_secret("") == ""


@pytest.mark.asyncio
async def test_event_bus_pub_sub() -> None:
    """Verify async EventBus subscription, publishing, and unsubscription."""
    bus = EventBus()
    received_tx: list[TransactionRecordedEvent] = []
    received_pomo: list[PomodoroUpdatedEvent] = []

    async def on_tx(event: TransactionRecordedEvent) -> None:
        received_tx.append(event)

    async def on_pomo(event: PomodoroUpdatedEvent) -> None:
        received_pomo.append(event)

    bus.subscribe(TransactionRecordedEvent, on_tx)
    bus.subscribe(PomodoroUpdatedEvent, on_pomo)

    await bus.publish(TransactionRecordedEvent(title="拉麵", amount=280, category="餐飲"))
    await bus.publish(
        PomodoroUpdatedEvent(
            task_title="Milestone 2",
            remaining_sec=1200,
            total_sec=1500,
            progress_pct=20,
            status="running",
        )
    )

    assert len(received_tx) == 1
    assert received_tx[0].title == "拉麵"
    assert len(received_pomo) == 1
    assert received_pomo[0].progress_pct == 20

    bus.unsubscribe(TransactionRecordedEvent, on_tx)
    await bus.publish(TransactionRecordedEvent(title="咖啡", amount=120, category="餐飲"))
    assert len(received_tx) == 1

    reminder = ReminderTriggeredEvent(item_id=1, kind="reminder", title="記帳", message="記得記帳")
    notify = AgentNotificationEvent(title="提醒", message="早安")
    assert reminder.item_id == 1
    assert notify.avatar_mood == "happy"
