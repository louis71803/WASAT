"""Tests for Firefly III adapter, top-4 category aggregation, EventBus, and 503 fallback."""

from datetime import date

import httpx
import respx
from app.core.events import TransactionRecordedEvent, event_bus
from app.main import app
from fastapi.testclient import TestClient

MOCK_FIREFLY_URL = "http://mock-firefly.local:18080"


def _sample_firefly_transactions(today_str: str) -> dict:
    """Return mocked Firefly III /api/v1/transactions payload with 5 categories."""
    return {
        "data": [
            {
                "id": "101",
                "attributes": {
                    "transactions": [
                        {
                            "description": "晚餐拉麵",
                            "amount": "280.00",
                            "category_name": "餐飲",
                            "currency_code": "TWD",
                            "date": f"{today_str}T19:30:00+08:00",
                        }
                    ]
                },
            },
            {
                "id": "102",
                "attributes": {
                    "transactions": [
                        {
                            "description": "高鐵票",
                            "amount": "1500.00",
                            "category_name": "交通",
                            "currency_code": "TWD",
                            "date": f"{today_str}T09:00:00+08:00",
                        }
                    ]
                },
            },
            {
                "id": "103",
                "attributes": {
                    "transactions": [
                        {
                            "description": "電影票",
                            "amount": "600.00",
                            "category_name": "娛樂",
                            "currency_code": "TWD",
                            "date": f"{today_str}T21:00:00+08:00",
                        }
                    ]
                },
            },
            {
                "id": "104",
                "attributes": {
                    "transactions": [
                        {
                            "description": "技術書",
                            "amount": "450.00",
                            "category_name": "學習",
                            "currency_code": "TWD",
                            "date": f"{today_str}T14:00:00+08:00",
                        }
                    ]
                },
            },
            {
                "id": "105",
                "attributes": {
                    "transactions": [
                        {
                            "description": "日用品",
                            "amount": "170.00",
                            "category_name": "居家",
                            "currency_code": "TWD",
                            "date": f"{today_str}T11:00:00+08:00",
                        }
                    ]
                },
            },
        ]
    }


@respx.mock
def test_finance_summary_top_4_categories_and_record_event() -> None:
    """Verify top-4 category aggregation ('其他' merge) and TransactionRecordedEvent emission."""
    today_str = date.today().isoformat()

    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json=_sample_firefly_transactions(today_str))
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/available-budgets").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "1", "attributes": {"amount": "15000.00"}}]},
        )
    )
    respx.post(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(
            200,
            json={"data": {"id": "999", "attributes": {}}},
        )
    )

    published_events: list[TransactionRecordedEvent] = []

    async def capture_tx(event: TransactionRecordedEvent) -> None:
        published_events.append(event)

    with TestClient(app) as client:
        event_bus.subscribe(TransactionRecordedEvent, capture_tx)
        client.put(
            "/api/v1/settings",
            json={
                "firefly_base_url": MOCK_FIREFLY_URL,
                "firefly_api_token": "mock-pat-token-12345678",
                "currency": "TWD",
            },
        )

        summary_resp = client.get("/api/v1/finance/summary?range=month")
        assert summary_resp.status_code == 200
        summary = summary_resp.json()
        assert summary["month_spent"] == 3000.0
        assert summary["today_spent"] == 3000.0
        assert summary["month_budget"] == 15000.0
        assert summary["month_remaining"] == 12000.0

        top_cats = summary["top_categories"]
        assert len(top_cats) == 4
        assert top_cats[0]["name"] == "交通"
        assert top_cats[0]["amount"] == 1500.0
        assert top_cats[1]["name"] == "娛樂"
        assert top_cats[2]["name"] == "學習"
        # 4th category merges '餐飲' (280) + '居家' (170) = 450 into '其他'
        assert top_cats[3]["name"] == "其他"
        assert top_cats[3]["amount"] == 450.0
        assert sum(c["pct"] for c in top_cats) == 100

        post_resp = client.post(
            "/api/v1/finance/transactions",
            json={
                "title": "晚餐拉麵",
                "amount": 280,
                "category": "餐飲",
                "currency": "TWD",
            },
        )
        assert post_resp.status_code == 201
        tx_data = post_resp.json()
        assert tx_data["id"] == "999"
        assert tx_data["title"] == "晚餐拉麵"

        assert len(published_events) == 1
        ev = published_events[0]
        assert ev.title == "晚餐拉麵"
        assert ev.amount == 280.0
        assert ev.month_remaining == 12000.0
        assert len(ev.top_categories) == 4


@respx.mock
def test_finance_graceful_503_when_firefly_unreachable() -> None:
    """Verify finance endpoints return structured HTTP 503 when Firefly is down or unconfigured."""
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        side_effect=httpx.ConnectError("Connection refused")
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={
                "firefly_base_url": MOCK_FIREFLY_URL,
                "firefly_api_token": "mock-pat-token-12345678",
            },
        )

        resp = client.get("/api/v1/finance/summary")
        assert resp.status_code == 503
        err_body = resp.json()
        assert err_body["code"] == "FIREFLY_UNAVAILABLE"

        # Also test when token is cleared: ensure client catches configuration error
        client.put("/api/v1/settings", json={"firefly_api_token": ""})
        respx.post(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
            side_effect=httpx.ConnectError("Connection refused")
        )
        tx_resp = client.post(
            "/api/v1/finance/transactions",
            json={"title": "咖啡", "amount": 95, "category": "餐飲"},
        )
        assert tx_resp.status_code == 503
        assert tx_resp.json()["code"] == "FIREFLY_UNAVAILABLE"
