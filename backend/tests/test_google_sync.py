"""Tests for Milestone 10: Reminder personification & Google Calendar/Tasks one-way push sync."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from app.core.database import get_db_connection, init_db
from app.core.events import ProactiveMessageEvent, ReminderTriggeredEvent, event_bus
from app.cubic_gateway.hub import cubic_hub
from app.habits.schemas import HabitCreate, HabitUpdate
from app.habits.service import create_habit, delete_habit, update_habit
from app.integrations.google.oauth import (
    GOOGLE_TOKEN_ENDPOINT,
    GOOGLE_USERINFO_ENDPOINT,
    get_valid_access_token,
)
from app.integrations.google.sync_service import bind_google_sync_event_bus
from app.llm.base import LLMChunk, LLMConfigurationError, LLMResponse
from app.llm.factory import set_llm_client_override
from app.main import app
from app.proactive.service import bind_proactive_event_bus
from app.scheduler.engine import check_and_fire_reminders
from app.scheduler.schemas import ScheduleItemCreate, ScheduleItemUpdate
from app.scheduler.service import (
    create_schedule_item,
    delete_schedule_item,
    update_schedule_item,
)
from fastapi.testclient import TestClient


class MockReminderLLM:
    """Mock LLM returning a warm persona reminder or raising LLMConfigurationError."""

    def __init__(self, reply: str = "", should_fail: bool = False) -> None:
        self.reply = reply
        self.should_fail = should_fail

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        if self.should_fail:
            raise LLMConfigurationError("Simulated LLM offline error")
        return LLMResponse(content=self.reply, tool_calls=[], model="mock-worker")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        yield LLMChunk(delta_text=self.reply, tool_calls=[], finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "OK"


@pytest.mark.asyncio
async def test_reminder_personification_chat_persistence_and_no_duplicate_cubic(
    isolated_test_env: Path,
) -> None:
    """Verify due reminder writes persona message to chat, fires ProactiveMessageEvent once, and degrades gracefully."""
    await init_db(isolated_test_env)
    cubic_hub.bind_event_bus()
    bind_proactive_event_bus()

    proactive_events: list[ProactiveMessageEvent] = []

    async def on_proactive(ev: ProactiveMessageEvent) -> None:
        proactive_events.append(ev)

    event_bus.subscribe(ProactiveMessageEvent, on_proactive)

    # Confirm cubic_hub is NOT directly subscribed to ReminderTriggeredEvent
    direct_handlers = event_bus._subscribers.get(ReminderTriggeredEvent, [])
    assert len(direct_handlers) == 1  # Only proactive._on_reminder_triggered_event

    # 1. Test with working LLM even when feature_proactive_enabled is False
    set_llm_client_override(
        MockReminderLLM(reply="主人，11點囉！該打開《說理》讀 50 頁了，需要幫你開個番茄鐘嗎？")
    )
    due_iso = (datetime.now(UTC) - timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT INTO app_settings (key, value, is_secret) VALUES ('feature_proactive_enabled', 'false', 0)"
        )
        await db.execute(
            """
            INSERT INTO schedule_items (id, kind, title, description, status, remind_at, max_delay_hours)
            VALUES (10, 'reminder', '讀《說理》', '讀 50 頁', 'pending', ?, 2)
            """,
            (due_iso,),
        )
        await db.commit()

        fired = await check_and_fire_reminders(db)
        assert fired == [10]

        assert len(proactive_events) == 1
        ev = proactive_events[0]
        assert ev.rule_id == 0
        assert ev.rule_name == "讀《說理》"
        assert ev.notification_id is not None
        assert ev.conversation_id is not None
        assert ev.message_id is not None
        assert "《說理》" in ev.content

        notif_cur = await db.execute(
            "SELECT source_type, title, message, status FROM notifications WHERE id = ?",
            (ev.notification_id,),
        )
        notif_row = await notif_cur.fetchone()
        assert notif_row is not None
        assert notif_row["source_type"] == "reminder"
        assert notif_row["status"] == "pending"
        assert "番茄鐘" in str(notif_row["message"])

        msg_row = await (
            await db.execute(
                """
                SELECT m.role, m.content, c.channel FROM messages m
                JOIN conversations c ON c.id = m.conversation_id
                WHERE m.id = ?
                """,
                (ev.message_id,),
            )
        ).fetchone()
        assert msg_row is not None
        assert msg_row["role"] == "assistant"
        assert msg_row["channel"] == "main"
        assert "番茄鐘" in str(msg_row["content"])

        # 2. Test LLM offline fallback -> still delivers friendly reminder without dropping
        set_llm_client_override(MockReminderLLM(should_fail=True))
        await db.execute(
            """
            INSERT INTO schedule_items (id, kind, title, description, status, remind_at, max_delay_hours)
            VALUES (11, 'reminder', '吃維他命', '飯後一顆', 'pending', ?, 2)
            """,
            (due_iso,),
        )
        await db.commit()

        fired2 = await check_and_fire_reminders(db)
        assert fired2 == [11]
        assert len(proactive_events) == 2
        assert proactive_events[1].notification_id is not None
        assert "吃維他命" in proactive_events[1].content
        assert "飯後一顆" in proactive_events[1].content


@respx.mock
def test_google_oauth_flow_callback_redirects_and_token_refresh(
    isolated_test_env: Path,
) -> None:
    """Verify OAuth config masking, authorize URL, 302 callback on cancel/error/success, and auto-refresh."""
    respx.post(GOOGLE_TOKEN_ENDPOINT).mock(
        return_value=httpx.Response(
            200,
            json={
                "access_token": "ya29.initial_access_token",
                "refresh_token": "1//initial_refresh_token",
                "expires_in": 3600,
            },
        )
    )
    respx.get(GOOGLE_USERINFO_ENDPOINT).mock(
        return_value=httpx.Response(200, json={"email": "architect@wasat.dev"})
    )

    with TestClient(app) as client:
        # 1. Save Client ID & Secret and verify masking
        cfg_resp = client.put(
            "/api/v1/integrations/google/config",
            json={
                "client_id": "1234567890-abcdefg.apps.googleusercontent.com",
                "client_secret": "GOCSPX-my_super_secret_val",
                "sync_calendar": True,
                "sync_tasks": True,
            },
        )
        assert cfg_resp.status_code == 200
        status_json = cfg_resp.json()
        assert status_json["configured"] is True
        assert "****" in status_json["client_id_masked"]
        assert "****" in status_json["client_secret_masked"]

        # 2. Generate authorize URL
        auth_resp = client.get(
            "/api/v1/integrations/google/auth-url?redirect_uri=http://localhost:8000/api/v1/integrations/google/callback"
        )
        assert auth_resp.status_code == 200
        state = auth_resp.json()["state"]
        assert "calendar.events" in auth_resp.json()["authorize_url"]

        # 3. User clicks Cancel on Google consent screen (?error=access_denied without code) -> HTTP 302 (never 422)
        cancel_cb = client.get(
            "/api/v1/integrations/google/callback?error=access_denied",
            follow_redirects=False,
        )
        assert cancel_cb.status_code == 302
        assert "/settings?google_auth=error&reason=access_denied" in cancel_cb.headers["location"]
        assert "text/html" not in cancel_cb.headers.get("content-type", "")

        # 4. Invalid state -> HTTP 302 error redirect
        bad_state_cb = client.get(
            "/api/v1/integrations/google/callback?code=xyz&state=wrong_state",
            follow_redirects=False,
        )
        assert bad_state_cb.status_code == 302
        assert "google_auth=error" in bad_state_cb.headers["location"]

        # 5. Valid callback -> HTTP 302 success redirect & connected status
        ok_cb = client.get(
            f"/api/v1/integrations/google/callback?code=valid_code_123&state={state}",
            follow_redirects=False,
        )
        assert ok_cb.status_code == 302
        assert ok_cb.headers["location"] == "/settings?google_auth=success"

        after_status = client.get("/api/v1/integrations/google/status").json()
        assert after_status["connected"] is True
        assert after_status["enabled"] is True
        assert after_status["account_email"] == "architect@wasat.dev"

        # 6. Disconnect clears tokens but keeps client_id configured
        disc = client.post("/api/v1/integrations/google/disconnect").json()
        assert disc["connected"] is False
        assert disc["configured"] is True


@pytest.mark.asyncio
@respx.mock
async def test_google_token_auto_refresh_and_one_way_push_mapping(
    isolated_test_env: Path,
) -> None:
    """Verify auto-refresh when token expiring, and strict mapping: schedule->Event, todo/reminder/end_date habit->Task."""
    await init_db(isolated_test_env)
    bind_google_sync_event_bus()

    # Mock token refresh endpoint
    respx.post(GOOGLE_TOKEN_ENDPOINT).mock(
        return_value=httpx.Response(
            200,
            json={"access_token": "ya29.refreshed_token", "expires_in": 3600},
        )
    )

    # Mock Google Calendar API v3
    cal_post = respx.post("https://www.googleapis.com/calendar/v3/calendars/primary/events").mock(
        return_value=httpx.Response(200, json={"id": "gcal_ev_101", "etag": '"etag_ev_1"'})
    )
    cal_del = respx.delete(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events/gcal_ev_101"
    ).mock(return_value=httpx.Response(204))

    # Mock Google Tasks API v1
    task_counter = 0

    def _create_task_side_effect(request: httpx.Request) -> httpx.Response:
        nonlocal task_counter
        task_counter += 1
        return httpx.Response(
            200, json={"id": f"gtask_{task_counter}", "etag": f'"etag_t_{task_counter}"'}
        )

    task_post = respx.post("https://tasks.googleapis.com/tasks/v1/lists/%40default/tasks").mock(
        side_effect=_create_task_side_effect
    )
    task_patch = respx.patch(
        url__regex=r"https://tasks\.googleapis\.com/tasks/v1/lists/%40default/tasks/gtask_\d+"
    ).mock(return_value=httpx.Response(200, json={"id": "gtask_1", "etag": '"etag_patched"'}))
    task_del = respx.delete(
        url__regex=r"https://tasks\.googleapis\.com/tasks/v1/lists/%40default/tasks/gtask_\d+"
    ).mock(return_value=httpx.Response(204))

    async with get_db_connection(isolated_test_env) as db:
        # Configure Google with an expired access_token to trigger automatic refresh
        expired_iso = (datetime.now(UTC) - timedelta(minutes=5)).isoformat()
        from app.integrations.google.oauth import upsert_google_setting

        await upsert_google_setting(db, "google_enabled", "true")
        await upsert_google_setting(db, "google_client_id", "cid_test")
        await upsert_google_setting(db, "google_client_secret", "csec_test", is_secret=True)
        await upsert_google_setting(db, "google_access_token", "expired_tok", is_secret=True)
        await upsert_google_setting(db, "google_refresh_token", "valid_ref_tok", is_secret=True)
        await upsert_google_setting(db, "google_token_expires_at", expired_iso)
        await db.commit()

        refreshed = await get_valid_access_token(db)
        assert refreshed == "ya29.refreshed_token"

        # 1. Create schedule item (kind='schedule') -> pushed to Google Calendar Event
        sched = await create_schedule_item(
            db,
            ScheduleItemCreate(
                kind="schedule",
                title="產品架構評審",
                description="討論 M10",
                start_at="2026-12-15T14:00:00",
            ),
        )
        assert cal_post.called
        assert not task_post.called

        # 2. Create todo item (kind='todo') -> pushed to Google Tasks
        todo = await create_schedule_item(
            db,
            ScheduleItemCreate(
                kind="todo",
                title="購買咖啡豆",
                start_at="2026-12-16T10:00:00",
            ),
        )
        assert task_post.call_count == 1

        # Complete todo -> patches Google Task with status='completed'
        await update_schedule_item(db, todo.id, ScheduleItemUpdate(status="done"))
        assert task_patch.called

        # 3. Create habit WITHOUT end_date -> MUST NOT push to Google Tasks or Calendar
        await create_habit(
            db,
            HabitCreate(name="每日喝水", icon="💧", target_per_day=8, unit="杯", end_date=None),
        )
        assert task_post.call_count == 1

        # 4. Create habit WITH end_date -> MUST push to Google Tasks (entity_type='habit', provider='google_tasks')
        dated_habit = await create_habit(
            db,
            HabitCreate(
                name="閱讀《說理》",
                icon="📚",
                target_per_day=50,
                unit="頁",
                end_date="2026-12-31",
            ),
        )
        assert task_post.call_count == 2
        link_cur = await db.execute(
            "SELECT entity_type, provider, external_id FROM external_sync_links WHERE entity_type = 'habit' AND local_item_id = ?",
            (dated_habit.id,),
        )
        link_row = await link_cur.fetchone()
        assert link_row is not None
        assert link_row["provider"] == "google_tasks"
        assert link_row["external_id"] == "gtask_2"

        # 5. Clear end_date on habit -> deletes Google Task and removes link
        await update_habit(db, dated_habit.id, HabitUpdate(end_date=None))
        assert task_del.called
        link_after = await (
            await db.execute(
                "SELECT id FROM external_sync_links WHERE entity_type = 'habit' AND local_item_id = ?",
                (dated_habit.id,),
            )
        ).fetchone()
        assert link_after is None

        # 6. Delete schedule -> deletes Google Calendar Event and removes link
        await delete_schedule_item(db, sched.id)
        assert cal_del.called

        # 7. Delete habit when linked -> deletes Google Task
        dated_habit2 = await create_habit(
            db,
            HabitCreate(
                name="晨跑挑戰",
                icon="🏃",
                target_per_day=5,
                unit="公里",
                end_date="2026-12-25",
            ),
        )
        await delete_habit(db, dated_habit2.id)
        assert task_del.call_count >= 2


@respx.mock
def test_google_sync_now_batch_endpoint(isolated_test_env: Path) -> None:
    """Verify POST /api/v1/integrations/google/sync-now batch-pushes unsynced schedule items and dated habits."""
    respx.post("https://www.googleapis.com/calendar/v3/calendars/primary/events").mock(
        return_value=httpx.Response(200, json={"id": "batch_ev_1", "etag": '"e1"'})
    )
    respx.post("https://tasks.googleapis.com/tasks/v1/lists/%40default/tasks").mock(
        return_value=httpx.Response(200, json={"id": "batch_task_1", "etag": '"t1"'})
    )
    respx.get("https://www.googleapis.com/calendar/v3/calendars/primary/events").mock(
        return_value=httpx.Response(200, json={"items": []})
    )
    respx.get("https://tasks.googleapis.com/tasks/v1/lists/%40default/tasks").mock(
        return_value=httpx.Response(200, json={"items": []})
    )

    with TestClient(app) as client:
        # Create items while Google sync is disabled
        client.post(
            "/api/v1/scheduler/items",
            json={
                "kind": "schedule",
                "title": "年終檢討會議",
                "start_at": "2026-12-20T10:00:00",
            },
        )
        client.post(
            "/api/v1/habits",
            json={
                "name": "英文單字衝刺",
                "icon": "🔤",
                "target_per_day": 30,
                "unit": "個",
                "end_date": "2026-12-30",
            },
        )

        # Enable Google and inject valid token
        import asyncio

        from app.integrations.google.oauth import upsert_google_setting

        async def _enable_token() -> None:
            async with get_db_connection(isolated_test_env) as db:
                future_iso = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
                await upsert_google_setting(db, "google_enabled", "true")
                await upsert_google_setting(db, "google_access_token", "valid_tok", is_secret=True)
                await upsert_google_setting(db, "google_token_expires_at", future_iso)
                await db.commit()

        asyncio.run(_enable_token())

        sync_resp = client.post("/api/v1/integrations/google/sync-now")
        assert sync_resp.status_code == 200
        data = sync_resp.json()
        assert data["synced_events"] == 1
        assert data["synced_tasks"] == 1
        assert data["errors"] == []

        status_data = client.get("/api/v1/integrations/google/status").json()
        assert status_data["linked_count"] == 2


def test_google_credentials_strip_and_masked_values_never_overwrite(
    isolated_test_env: Path,
) -> None:
    """Verify client_id/client_secret are stripped on save and never overwritten by blanks, masks, or dots."""
    import asyncio

    from app.integrations.google.oauth import get_google_runtime_config

    with TestClient(app) as client:
        # 1. Save credentials with surrounding whitespace and newlines
        res1 = client.put(
            "/api/v1/integrations/google/config",
            json={
                "client_id": "  my-real-client-id.apps.googleusercontent.com \n",
                "client_secret": " \t GOCSPX-RealSecretValue9876 \n ",
            },
        )
        assert res1.status_code == 200

        async def _read_raw() -> tuple[str, str]:
            async with get_db_connection(isolated_test_env) as db:
                rt = await get_google_runtime_config(db)
                return rt.client_id, rt.client_secret

        cid, csec = asyncio.run(_read_raw())
        assert cid == "my-real-client-id.apps.googleusercontent.com"
        assert csec == "GOCSPX-RealSecretValue9876"

        # 2. Toggle switches only & send masked/blank/dotted payloads -> must NOT overwrite real credentials
        for bad_val in ("", "   ", "****1234", "GO****9876", "**********", "••••••••••"):
            res2 = client.put(
                "/api/v1/integrations/google/config",
                json={
                    "enabled": True,
                    "sync_calendar": False,
                    "client_id": bad_val,
                    "client_secret": bad_val,
                },
            )
            assert res2.status_code == 200
            cid_after, csec_after = asyncio.run(_read_raw())
            assert cid_after == "my-real-client-id.apps.googleusercontent.com"
            assert csec_after == "GOCSPX-RealSecretValue9876"

