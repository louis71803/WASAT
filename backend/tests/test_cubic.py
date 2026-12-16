"""Tests for Cubic gateway WebSocket hub, four-state protocol, Unicode truncation, and EventBus bridging."""

from pathlib import Path

from app.core.events import (
    PomodoroUpdatedEvent,
    ReminderTriggeredEvent,
    TransactionRecordedEvent,
    event_bus,
)
from app.cubic_gateway.protocol import truncate_unicode
from app.main import app
from fastapi.testclient import TestClient


def test_unicode_safe_truncation() -> None:
    """Verify strict Unicode code-point truncation with ellipsis suffix."""
    short_text = "晚餐拉麵"
    assert truncate_unicode(short_text, 16) == "晚餐拉麵"
    assert len(truncate_unicode(short_text, 16)) == 4

    long_title = "這是一個非常非常非常長的個人記帳項目備註說明"
    truncated = truncate_unicode(long_title, 16)
    assert len(truncated) == 16
    assert truncated.endswith("…")

    category_long = "超級美味的日本料理"
    trunc_cat = truncate_unicode(category_long, 8)
    assert len(trunc_cat) == 8
    assert trunc_cat.endswith("…")


def test_cubic_rest_endpoints(isolated_test_env: Path) -> None:
    """Verify GET /api/v1/cubic/status and POST /api/v1/cubic/simulate."""
    with TestClient(app) as client:
        # Check initial status
        status_resp = client.get("/api/v1/cubic/status")
        assert status_resp.status_code == 200
        status_data = status_resp.json()
        assert status_data["current_state"] in ("IDLE", "FINANCE_POPUP", "POMODORO", "AGENT_NOTIFY")

        # Simulate FINANCE_POPUP
        sim_resp = client.post(
            "/api/v1/cubic/simulate",
            json={
                "state": "FINANCE_POPUP",
                "title": "特濃豚骨叉燒拉麵大碗",  # > 8 chars, test truncation
                "amount": 320.0,
                "category": "日式拉麵餐飲",  # > 4 chars
            },
        )
        assert sim_resp.status_code == 200
        sim_data = sim_resp.json()
        assert sim_data["state"] == "FINANCE_POPUP"
        payload = sim_data["payload"]
        assert payload["today_spent"] == 320.0
        assert len(payload["last_tx"]["title"]) <= 16
        assert len(payload["last_tx"]["category"]) <= 8

        # Simulate POMODORO
        pomo_sim = client.post(
            "/api/v1/cubic/simulate",
            json={
                "state": "POMODORO",
                "title": "超高強度心流專注開發任務",
            },
        )
        assert pomo_sim.status_code == 200
        assert pomo_sim.json()["state"] == "POMODORO"

        # Simulate AGENT_NOTIFY
        notify_sim = client.post(
            "/api/v1/cubic/simulate",
            json={
                "state": "AGENT_NOTIFY",
                "title": "每日夜間記帳提醒",
                "message": "今天過得充實嗎？記得花一分鐘記錄今日支出喔！",
            },
        )
        assert notify_sim.status_code == 200
        assert notify_sim.json()["state"] == "AGENT_NOTIFY"


def test_cubic_websocket_flow_and_key_events(isolated_test_env: Path) -> None:
    """Verify /ws/cubic handshake, heartbeat ping/pong, and key event state transitions."""
    with TestClient(app) as client, client.websocket_connect("/ws/cubic") as ws:
        # 1. Server sends initial snapshot on connect
        init_frame = ws.receive_json()
        assert init_frame["type"] == "state_update"

        # 2. Client sends hello handshake
        ws.send_json(
            {
                "type": "hello",
                "client_type": "virtual_web",
                "device_id": "test-web-sim-01",
                "capabilities": ["display", "keys"],
            }
        )
        hello_ack = ws.receive_json()
        assert hello_ack["type"] == "state_update"

        # 3. Client sends ping heartbeat
        ws.send_json({"type": "ping"})
        pong_frame = ws.receive_json()
        assert pong_frame["type"] == "pong"
        assert "timestamp" in pong_frame

        # 4. Client sends key_event HOME -> returns to IDLE
        ws.send_json({"type": "key_event", "key": "HOME", "action": "SHORT"})
        idle_frame = ws.receive_json()
        assert idle_frame["type"] == "state_update"
        assert idle_frame["state"] == "IDLE"
        assert "time_str" in idle_frame["payload"]


def test_event_bus_triggers_cubic_broadcast(isolated_test_env: Path) -> None:
    """Verify publishing domain events pushes state_update frames through /ws/cubic."""
    with TestClient(app) as client, client.websocket_connect("/ws/cubic") as ws:
        # Consume initial snapshot
        _ = ws.receive_json()

        # Broadcast TransactionRecordedEvent
        import asyncio

        asyncio.run(
            event_bus.publish(
                TransactionRecordedEvent(
                    title="晚餐生魚片丼飯定食",
                    amount=480.0,
                    category="餐飲",
                    currency="TWD",
                    today_spent=650.0,
                    month_budget=15000.0,
                    month_remaining=9240.0,
                    top_categories=[
                        {"name": "餐飲", "amount": 3200, "pct": 55, "color": "#F97316"},
                        {"name": "交通", "amount": 1100, "pct": 19, "color": "#3B82F6"},
                    ],
                )
            )
        )

        tx_frame = ws.receive_json()
        assert tx_frame["type"] == "state_update"
        assert tx_frame["state"] == "FINANCE_POPUP"
        assert tx_frame["payload"]["last_tx"]["title"] == "晚餐生魚片丼飯定食"
        assert tx_frame["payload"]["today_spent"] == 650.0

        # Broadcast PomodoroUpdatedEvent
        asyncio.run(
            event_bus.publish(
                PomodoroUpdatedEvent(
                    task_title="架構重構",
                    remaining_sec=1140,
                    total_sec=1500,
                    progress_pct=24,
                    status="running",
                )
            )
        )

        pomo_frame = ws.receive_json()
        assert pomo_frame["type"] == "state_update"
        assert pomo_frame["state"] == "POMODORO"
        assert pomo_frame["payload"]["task_title"] == "架構重構"

        # Broadcast ReminderTriggeredEvent (routed through proactive -> ProactiveMessageEvent -> Cubic)
        asyncio.run(
            event_bus.publish(
                ReminderTriggeredEvent(
                    item_id=99,
                    kind="reminder",
                    title="喝水休息",
                    description="已經專注 50 分鐘，站起來喝杯水吧！",
                    message="已經專注 50 分鐘，站起來喝杯水吧！",
                )
            )
        )

        notify_frame = ws.receive_json()
        assert notify_frame["type"] == "state_update"
        assert notify_frame["state"] == "AGENT_NOTIFY"
        assert notify_frame["payload"]["title"] == "喝水休息"


def test_cubic_idle_context_refresh_loads_next_schedule(isolated_test_env: Path) -> None:
    """Verify hello handshake refreshes IDLE next_event from upcoming pending SQLite schedule_items."""
    from datetime import UTC, datetime, timedelta

    future_start = (datetime.now(UTC) + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with TestClient(app) as client:
        client.post(
            "/api/v1/scheduler/items",
            json={
                "kind": "schedule",
                "title": "記帳回顧",
                "start_at": future_start,
                "status": "pending",
            },
        )
        client.post("/api/v1/cubic/simulate", json={"state": "IDLE"})
        with client.websocket_connect("/ws/cubic") as ws:
            init_frame = ws.receive_json()
            assert init_frame["state"] == "IDLE"
            assert "記帳回顧" in init_frame["payload"]["next_event"]
