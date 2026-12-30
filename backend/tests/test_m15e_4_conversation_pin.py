"""Milestone 15E.4 tests: idempotent conversations.is_pinned migration, PATCH toggle, and pinned-first ordering."""

from pathlib import Path

import aiosqlite
import pytest
from app.core.database import get_db_connection, init_db
from app.main import app
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_conversations_is_pinned_idempotent_migration(isolated_test_env: Path) -> None:
    """Legacy conversations table without is_pinned migrates cleanly and stays idempotent."""
    async with aiosqlite.connect(isolated_test_env) as raw_db:
        await raw_db.execute(
            """
            CREATE TABLE conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'web',
                is_archived INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        await raw_db.execute("INSERT INTO conversations (title) VALUES ('Legacy Thread')")
        await raw_db.commit()

    await init_db()
    await init_db()  # idempotent second run

    async with get_db_connection() as db:
        cols = {str(r["name"]) for r in await (await db.execute("PRAGMA table_info(conversations)")).fetchall()}
        assert "is_pinned" in cols
        row = await (await db.execute("SELECT title, is_pinned FROM conversations WHERE title = 'Legacy Thread'")).fetchone()
        assert row is not None
        assert int(row["is_pinned"]) == 0


@pytest.mark.asyncio
async def test_conversation_pin_patch_and_pinned_first_ordering() -> None:
    """PATCH /api/v1/agent/conversations/{id} toggles is_pinned and GET sorts pinned conversations first."""
    await init_db()
    async with get_db_connection() as db:
        c1 = int((await db.execute(
            "INSERT INTO conversations (title, channel, updated_at) VALUES ('Older Thread', 'main', '2026-12-28 10:00:00')"
        )).lastrowid or 1)
        c2 = int((await db.execute(
            "INSERT INTO conversations (title, channel, updated_at) VALUES ('Newer Thread', 'main', '2026-12-30 10:00:00')"
        )).lastrowid or 2)
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Initially Newer Thread comes first
        r0 = await client.get("/api/v1/agent/conversations")
        assert r0.status_code == 200
        ids0 = [item["id"] for item in r0.json()]
        assert ids0[:2] == [c2, c1]

        # Pin Older Thread -> must move to top
        rp = await client.patch(f"/api/v1/agent/conversations/{c1}", json={"is_pinned": True})
        assert rp.status_code == 200
        assert rp.json()["is_pinned"] is True

        r1 = await client.get("/api/v1/agent/conversations")
        assert r1.status_code == 200
        ids1 = [item["id"] for item in r1.json()]
        assert ids1[0] == c1
        assert r1.json()[0]["is_pinned"] is True

        # Unpin Older Thread and restore older timestamp -> Newer Thread leads again
        ru = await client.patch(f"/api/v1/agent/conversations/{c1}", json={"is_pinned": False, "title": "Renamed Thread"})
        assert ru.status_code == 200
        assert ru.json()["is_pinned"] is False
        assert ru.json()["title"] == "Renamed Thread"
