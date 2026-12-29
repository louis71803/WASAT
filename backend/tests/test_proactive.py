"""Tests for M8 Proactive Companion, Feature Toggles, Worker Routing, Quiet Hours, and Persona CRUD."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from app.core.database import get_db_connection, init_db
from app.llm.base import LLMChunk, LLMResponse
from app.llm.factory import get_llm_client_for_provider, set_llm_client_override
from app.main import app
from app.proactive.scheduler import sync_proactive_jobs
from app.proactive.service import is_in_quiet_hours, trigger_proactive_rule
from app.scheduler.engine import scheduler_engine
from fastapi.testclient import TestClient


class CapturingMockLLM:
    """Mock LLM capturing system/user prompts sent by Proactive Companion."""

    def __init__(self, reply_text: str) -> None:
        self.reply_text = reply_text
        self.captured_messages: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.captured_messages.append(messages)
        return LLMResponse(content=self.reply_text, tool_calls=[], model="mock-worker")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        yield LLMChunk(delta_text=self.reply_text, tool_calls=[], finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "OK"


def test_default_rules_seeded_disabled_and_feature_toggles(isolated_test_env: Path) -> None:
    """Verify 3 non-duplicate template rules are seeded disabled (enabled=0) and feature toggles persist."""
    with TestClient(app) as client:
        rules = client.get("/api/v1/proactive/rules").json()
        assert len(rules) == 3
        assert all(r["enabled"] is False for r in rules)
        names = {r["name"] for r in rules}
        assert "喝水與伸展提醒" not in names
        assert "午後近況與排程關懷" in names
        assert "每週生活與習慣回顧" in names

        # Default feature toggles are all True
        settings = client.get("/api/v1/settings").json()
        assert settings["feature_habits_enabled"] is True
        assert settings["feature_proactive_enabled"] is True
        assert settings["feature_reviews_enabled"] is True

        # Disable feature_reviews_enabled
        updated = client.put(
            "/api/v1/settings",
            json={"feature_reviews_enabled": False, "feature_habits_enabled": False},
        ).json()
        assert updated["feature_reviews_enabled"] is False
        assert updated["feature_habits_enabled"] is False


def test_overnight_quiet_hours_logic() -> None:
    """Verify is_in_quiet_hours accurately handles overnight ranges like 23:00-08:00."""
    assert is_in_quiet_hours(datetime(2026, 12, 12, 23, 30), "23:00", "08:00") is True
    assert is_in_quiet_hours(datetime(2026, 12, 12, 3, 15), "23:00", "08:00") is True
    assert is_in_quiet_hours(datetime(2026, 12, 12, 7, 59), "23:00", "08:00") is True
    assert is_in_quiet_hours(datetime(2026, 12, 12, 8, 0), "23:00", "08:00") is False
    assert is_in_quiet_hours(datetime(2026, 12, 12, 15, 0), "23:00", "08:00") is False


@pytest.mark.asyncio
async def test_worker_provider_routing_and_fallback(isolated_test_env: Path) -> None:
    """Verify get_llm_client_for_provider routes to worker_provider_id and falls back smoothly."""
    await init_db(isolated_test_env)
    set_llm_client_override(None)

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active)
            VALUES
              ('Main Cloud', 'openai_compatible', 'https://api.example.com/v1', '', 'gpt-4o', 1),
              ('Fast Local', 'openai_compatible', 'http://localhost:11434/v1', '', 'qwen2.5:3b', 0)
            """
        )
        await db.commit()
        cur = await db.execute("SELECT id FROM llm_providers WHERE name = 'Fast Local'")
        worker_id = int((await cur.fetchone())["id"])

        worker_client = await get_llm_client_for_provider(db, worker_id)
        assert getattr(worker_client, "model", "") == "qwen2.5:3b"

        # Non-existent provider ID falls back cleanly to active primary
        fallback_client = await get_llm_client_for_provider(db, 99999)
        assert getattr(fallback_client, "model", "") == "gpt-4o"


@pytest.mark.asyncio
async def test_proactive_scheduler_registers_daily_weekly_monthly_jobs(isolated_test_env: Path) -> None:
    """Verify sync_proactive_jobs registers interval, daily, weekly, and monthly rules."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute("UPDATE proactive_rules SET enabled = 1")
        await db.execute(
            """
            INSERT INTO proactive_rules (name, rule_type, trigger_type, day_of_month, time_of_day, enabled)
            VALUES ('每月回顧', 'monthly_review', 'monthly', 15, '19:30', 1)
            """
        )
        await db.commit()
        count = await sync_proactive_jobs(db)
        assert count == 4
        job_ids = {j.id for j in scheduler_engine.scheduler.get_jobs()}
        assert any(jid.startswith("proactive_rule_") for jid in job_ids)

        # Clean up scheduler jobs
        await db.execute("UPDATE proactive_rules SET enabled = 0")
        await db.commit()
        assert await sync_proactive_jobs(db) == 0


@pytest.mark.asyncio
async def test_proactive_trigger_context_quiet_skip_and_toggle_skip(isolated_test_env: Path) -> None:
    """Verify trigger injects persona/habits/schedule context, skips quiet/disabled, and writes chat."""
    await init_db(isolated_test_env)
    mock_llm = CapturingMockLLM("主人下午好～剛看到你今天還沒喝水，記得起來伸展喝口溫水喔！")
    set_llm_client_override(mock_llm)

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT INTO habits (name, icon, target_per_day, unit) VALUES ('喝水', '💧', 8, '杯')"
        )
        await db.execute(
            "INSERT INTO schedule_items (kind, title, status) VALUES ('todo', '整理週報', 'pending')"
        )
        await db.commit()

        # 1. Trigger during quiet hours (force=False) -> skipped
        # 2026-12-12 16:00 UTC = 2026-12-13 00:00 Asia/Taipei (inside 23:00-08:00)
        quiet_utc = datetime(2026, 12, 12, 16, 0, tzinfo=UTC)
        skip_quiet = await trigger_proactive_rule(db, 1, force=False, now_utc=quiet_utc)
        assert skip_quiet is not None
        assert skip_quiet.status == "skipped"
        assert "quiet hours" in skip_quiet.reason.lower()

        # 2. Disable feature_reviews_enabled and try rule #2 (finance_review) -> skipped
        await db.execute(
            "INSERT INTO app_settings (key, value, is_secret) VALUES ('feature_reviews_enabled', 'false', 0)"
        )
        await db.commit()
        day_utc = datetime(2026, 12, 12, 7, 0, tzinfo=UTC)  # 15:00 Asia/Taipei
        skip_review = await trigger_proactive_rule(db, 2, force=False, now_utc=day_utc)
        assert skip_review is not None
        assert skip_review.status == "skipped"

        # 3. Trigger rule #1 (checkin) during daytime -> writes standalone notification AND today's shared daily main thread
        ok_res = await trigger_proactive_rule(db, 1, force=False, now_utc=day_utc)
        assert ok_res is not None
        assert ok_res.status == "triggered"
        assert ok_res.notification_id is not None
        assert ok_res.conversation_id is not None
        assert ok_res.message_id is not None
        assert "喝水" in ok_res.content

        # Verify context injected into LLM prompt
        user_ctx = mock_llm.captured_messages[0][1]["content"]
        assert "喝水(0/8杯" in user_ctx
        assert "整理週報" in user_ctx

        # Verify standalone notification stored in notifications table AND appended to today's main thread
        notif_cur = await db.execute(
            "SELECT source_type, title, message, status FROM notifications WHERE id = ?",
            (ok_res.notification_id,),
        )
        notif_row = await notif_cur.fetchone()
        assert notif_row is not None
        assert notif_row["source_type"] == "proactive"
        assert notif_row["status"] == "pending"
        assert notif_row["message"] == ok_res.content

        msg_row = await (
            await db.execute(
                """
                SELECT m.role, m.content, c.channel FROM messages m
                JOIN conversations c ON c.id = m.conversation_id
                WHERE m.id = ?
                """,
                (ok_res.message_id,),
            )
        ).fetchone()
        assert msg_row is not None
        assert msg_row["role"] == "assistant"
        assert msg_row["channel"] == "main"
        assert msg_row["content"] == ok_res.content


def test_proactive_event_triggers_cubic_and_persona_crud(isolated_test_env: Path) -> None:
    """Verify ProactiveMessageEvent broadcasts AGENT_NOTIFY over /ws/cubic and Persona CRUD protections."""
    mock_llm = CapturingMockLLM("晚安！今天記得順手把晚餐記個帳喔～")
    set_llm_client_override(mock_llm)

    with TestClient(app) as client:
        # 1. Persona CRUD & last-persona delete protection (fresh DB seeds Castor active + Pollux standby)
        personas = client.get("/api/v1/agent/personas").json()
        assert len(personas) == 2
        assert personas[0]["is_active"] is True
        assert personas[0]["avatar_pack_id"] == "official/castor"
        assert personas[1]["is_active"] is False
        assert personas[1]["avatar_pack_id"] == "official/pollux"
        default_id = personas[0]["id"]
        second_id = personas[1]["id"]

        # Deleting one of the two seeded twins succeeds, leaving 1 remaining
        assert client.delete(f"/api/v1/agent/personas/{second_id}").status_code == 204

        # Cannot delete last remaining persona
        del_last = client.delete(f"/api/v1/agent/personas/{default_id}")
        assert del_last.status_code == 400

        # Create second custom persona (active=True)
        created = client.post(
            "/api/v1/agent/personas",
            json={"name": "溫柔管家", "content_md": "# Custom\nBe warm.", "is_active": True},
        )
        assert created.status_code == 201
        custom_id = created.json()["id"]
        assert created.json()["is_active"] is True

        # Deleting active custom persona auto-activates remaining default persona
        del_custom = client.delete(f"/api/v1/agent/personas/{custom_id}")
        assert del_custom.status_code == 204
        after_del = client.get("/api/v1/agent/personas").json()
        assert len(after_del) == 1
        assert after_del[0]["is_active"] is True

        # 2. Proactive trigger pushes AGENT_NOTIFY over /ws/cubic
        with client.websocket_connect("/ws/cubic") as ws:
            _ = ws.receive_json()  # initial snapshot
            trig = client.post("/api/v1/proactive/rules/1/trigger?force=true")
            assert trig.status_code == 200
            assert trig.json()["status"] == "triggered"

            frame = ws.receive_json()
            assert frame["type"] == "state_update"
            assert frame["state"] == "AGENT_NOTIFY"
            assert "晚安" in frame["payload"]["message"]
