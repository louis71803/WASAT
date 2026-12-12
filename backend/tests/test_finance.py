"""Tests for Firefly III adapter, multi-currency summary, HITL drafts, 422 vs 503 separation."""

from datetime import date
from typing import Any

import httpx
import respx
from app.core.events import TransactionRecordedEvent, event_bus
from app.main import app
from fastapi.testclient import TestClient

MOCK_FIREFLY_URL = "http://mock-firefly.local:18080"


def _sample_firefly_transactions(today_str: str) -> dict[str, Any]:
    """Return mocked Firefly III /api/v1/transactions payload with 5 TWD categories + 1 EUR item."""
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
            {
                "id": "106",
                "attributes": {
                    "transactions": [
                        {
                            "description": "Dublin Bus Leap Card",
                            "amount": "25.50",
                            "category_name": "交通",
                            "currency_code": "EUR",
                            "date": f"{today_str}T08:00:00+00:00",
                        }
                    ]
                },
            },
        ]
    }


@respx.mock
def test_finance_summary_multi_currency_isolation_and_top_4() -> None:
    """Verify TWD and EUR transactions are never summed together, and top-4 merges '其他'."""
    today_str = date.today().isoformat()

    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json=_sample_firefly_transactions(today_str))
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/available-budgets").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {"id": "1", "attributes": {"amount": "15000.00", "currency_code": "TWD"}},
                    {"id": "2", "attributes": {"amount": "800.00", "currency_code": "EUR"}},
                ]
            },
        )
    )
    respx.post(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json={"data": {"id": "999", "attributes": {}}})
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

        # 1. Check TWD summary (must be 3000.0, NOT 3025.50)
        summary_resp = client.get("/api/v1/finance/summary?range=month&currency=TWD")
        assert summary_resp.status_code == 200
        summary = summary_resp.json()
        assert summary["currency"] == "TWD"
        assert set(summary["available_currencies"]) == {"TWD", "EUR"}
        assert summary["month_spent"] == 3000.0
        assert summary["today_spent"] == 3000.0
        assert summary["month_budget"] == 15000.0
        assert summary["month_remaining"] == 12000.0

        top_cats = summary["top_categories"]
        assert len(top_cats) == 4
        assert top_cats[0]["name"] == "交通"
        assert top_cats[0]["amount"] == 1500.0
        assert top_cats[3]["name"] == "其他"
        assert top_cats[3]["amount"] == 450.0

        # 2. Check EUR summary (must be 25.50, budget 800.0)
        eur_resp = client.get("/api/v1/finance/summary?range=month&currency=EUR")
        assert eur_resp.status_code == 200
        eur_summary = eur_resp.json()
        assert eur_summary["currency"] == "EUR"
        assert eur_summary["month_spent"] == 25.5
        assert eur_summary["month_budget"] == 800.0
        assert eur_summary["month_remaining"] == 774.5

        # 3. Direct manual transaction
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
        assert len(published_events) == 1


@respx.mock
def test_finance_options_and_hitl_draft_confirm_with_overrides() -> None:
    """Verify GET /options and two-phase Draft -> Confirm with account/currency override."""
    today_str = date.today().isoformat()
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/accounts").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "1",
                        "attributes": {
                            "name": "CTBC Cash",
                            "currency_code": "TWD",
                            "currency_symbol": "NT$",
                            "current_balance": "45000.00",
                            "active": True,
                        },
                    },
                    {
                        "id": "2",
                        "attributes": {
                            "name": "Revolut EUR",
                            "currency_code": "EUR",
                            "currency_symbol": "€",
                            "current_balance": "1200.50",
                            "active": True,
                        },
                    },
                ]
            },
        )
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/currencies").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {"id": "1", "attributes": {"code": "TWD", "name": "New Taiwan Dollar", "symbol": "NT$", "enabled": True}},
                    {"id": "2", "attributes": {"code": "EUR", "name": "Euro", "symbol": "€", "enabled": True}},
                ]
            },
        )
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/categories").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "1", "attributes": {"name": "餐飲"}}, {"id": "2", "attributes": {"name": "交通"}}]},
        )
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/tags").mock(
        return_value=httpx.Response(200, json={"data": [], "meta": {"pagination": {"total_pages": 1}}})
    )
    tx_post_route = respx.post(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json={"data": {"id": "777", "attributes": {}}})
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json=_sample_firefly_transactions(today_str))
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/available-budgets").mock(
        return_value=httpx.Response(200, json={"data": []})
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={
                "firefly_base_url": MOCK_FIREFLY_URL,
                "firefly_api_token": "mock-pat-token-12345678",
            },
        )

        # 1. Fetch options
        opts_resp = client.get("/api/v1/finance/options")
        assert opts_resp.status_code == 200
        opts = opts_resp.json()
        assert len(opts["accounts"]) == 2
        assert opts["accounts"][1]["name"] == "Revolut EUR"
        assert opts["accounts"][1]["currency_code"] == "EUR"
        assert [c["code"] for c in opts["currencies"]] == ["TWD", "EUR"]

        # 2. Step 1: Create pending draft (Firefly POST must NOT be called yet)
        draft_resp = client.post(
            "/api/v1/finance/drafts",
            json={
                "title": "Espresso Coffee",
                "amount": 4.5,
                "currency": "TWD",
                "source_name": "CTBC Cash",
                "category": "餐飲",
            },
        )
        assert draft_resp.status_code == 201
        draft = draft_resp.json()
        draft_id = draft["id"]
        assert draft["status"] == "pending"
        assert tx_post_route.call_count == 0

        # 3. Step 2: Confirm draft with user overrides (switch to Revolut EUR)
        confirm_resp = client.post(
            f"/api/v1/finance/drafts/{draft_id}/confirm",
            json={"source_name": "Revolut EUR", "currency": "EUR"},
        )
        assert confirm_resp.status_code == 200
        confirmed = confirm_resp.json()
        assert confirmed["status"] == "confirmed"
        assert confirmed["source_name"] == "Revolut EUR"
        assert confirmed["currency"] == "EUR"
        assert confirmed["firefly_tx_id"] == "777"
        assert tx_post_route.call_count == 1

        # 4. Create and cancel another draft
        draft2 = client.post(
            "/api/v1/finance/drafts",
            json={"title": "Cancel Me", "amount": 100, "currency": "TWD"},
        ).json()
        cancel_resp = client.post(f"/api/v1/finance/drafts/{draft2['id']}/cancel")
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == "cancelled"


@respx.mock
def test_finance_422_validation_vs_503_unavailable() -> None:
    """Verify Firefly HTTP 422 maps to 422 while connection failures map to 503."""
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        side_effect=httpx.ConnectError("Connection refused")
    )
    respx.post(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(
            422,
            json={"message": "The given data was invalid.", "errors": {"currency_code": ["Invalid currency"]}},
        )
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={
                "firefly_base_url": MOCK_FIREFLY_URL,
                "firefly_api_token": "mock-pat-token-12345678",
            },
        )

        # 503 when unreachable
        resp_503 = client.get("/api/v1/finance/summary")
        assert resp_503.status_code == 503
        assert resp_503.json()["code"] == "FIREFLY_UNAVAILABLE"

        # 422 when Firefly rejects invalid field
        resp_422 = client.post(
            "/api/v1/finance/transactions",
            json={"title": "Invalid Currency Tx", "amount": 50, "currency": "XYZ"},
        )
        assert resp_422.status_code == 422
        assert resp_422.json()["code"] == "FIREFLY_VALIDATION_ERROR"


@respx.mock
def test_finance_whitelist_warnings_abs_amount_transfer_recent_and_delete() -> None:
    """Verify draft negative coercion, whitelist warnings, transfer, recent list, and delete."""
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/accounts").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {"id": "1", "attributes": {"name": "CTBC Cash", "currency_code": "TWD", "active": True}},
                    {"id": "2", "attributes": {"name": "Revolut EUR", "currency_code": "EUR", "active": True}},
                ]
            },
        )
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/currencies").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {"id": "1", "attributes": {"code": "TWD", "name": "TWD", "symbol": "NT$", "enabled": True}},
                    {"id": "2", "attributes": {"code": "EUR", "name": "EUR", "symbol": "€", "enabled": True}},
                ]
            },
        )
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/categories").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/tags").mock(
        return_value=httpx.Response(200, json={"data": [], "meta": {"pagination": {"total_pages": 1}}})
    )
    respx.post(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json={"data": {"id": "555", "attributes": {}}})
    )
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "555",
                        "attributes": {
                            "transactions": [
                                {
                                    "description": "Transfer to Revolut",
                                    "amount": "1000.00",
                                    "type": "transfer",
                                    "category_name": "轉帳",
                                    "currency_code": "EUR",
                                    "source_name": "CTBC Cash",
                                    "destination_name": "Revolut EUR",
                                    "date": "2026-12-11T10:00:00+08:00",
                                }
                            ]
                        },
                    }
                ]
            },
        )
    )
    del_route = respx.delete(f"{MOCK_FIREFLY_URL}/api/v1/transactions/555").mock(
        return_value=httpx.Response(204)
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={
                "firefly_base_url": MOCK_FIREFLY_URL,
                "firefly_api_token": "mock-pat-token-12345678",
            },
        )

        # 1. Negative amount coerced to positive + invalid account/currency produces warnings
        draft_resp = client.post(
            "/api/v1/finance/drafts",
            json={
                "title": "Coffee",
                "amount": -120,
                "currency": "JPY",
                "source_name": "NonExistentBank",
            },
        )
        assert draft_resp.status_code == 201
        d = draft_resp.json()
        assert d["amount"] == 120.0
        assert d["is_valid"] is False
        assert len(d["validation_warnings"]) == 2

        # 2. Transfer transaction
        tr_resp = client.post(
            "/api/v1/finance/transactions",
            json={
                "title": "Transfer to Revolut",
                "amount": 1000,
                "tx_type": "transfer",
                "currency": "EUR",
                "source_name": "CTBC Cash",
                "destination_name": "Revolut EUR",
            },
        )
        assert tr_resp.status_code == 201
        assert tr_resp.json()["tx_type"] == "transfer"
        assert tr_resp.json()["destination_name"] == "Revolut EUR"

        # 3. Recent transactions list
        recent_resp = client.get("/api/v1/finance/transactions/recent?limit=5")
        assert recent_resp.status_code == 200
        items = recent_resp.json()
        assert len(items) == 1
        assert items[0]["id"] == "555"
        assert items[0]["tx_type"] == "transfer"

        # 4. Delete transaction
        del_resp = client.delete("/api/v1/finance/transactions/555")
        assert del_resp.status_code == 204
        assert del_route.call_count == 1


@respx.mock
def test_recent_transactions_filters_opening_balance_and_far_future() -> None:
    """Verify list_recent_transactions filters opening balances and events beyond 30 days."""
    respx.get(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "901",
                        "attributes": {
                            "transactions": [
                                {
                                    "description": "Initial balance for Bank",
                                    "amount": "10000.00",
                                    "type": "opening balance",
                                    "currency_code": "TWD",
                                    "date": "2027-09-01T00:00:00+08:00",
                                }
                            ]
                        },
                    },
                    {
                        "id": "902",
                        "attributes": {
                            "transactions": [
                                {
                                    "description": "午餐",
                                    "amount": "120.00",
                                    "type": "withdrawal",
                                    "currency_code": "TWD",
                                    "date": "2026-12-12T12:00:00+08:00",
                                }
                            ]
                        },
                    },
                ]
            },
        )
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={
                "firefly_base_url": MOCK_FIREFLY_URL,
                "firefly_api_token": "mock-pat-token-12345678",
            },
        )
        recent = client.get("/api/v1/finance/transactions/recent?limit=10").json()
        assert len(recent) == 1
        assert recent[0]["id"] == "902"
        assert recent[0]["title"] == "午餐"
