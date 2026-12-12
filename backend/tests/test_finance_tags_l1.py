"""Tests for Milestone 8.1: Firefly categories/tags pagination, default Cash Account omission, tags support, L1 profile PATCH/DELETE, and delete_user_preference."""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from app.agent.profile_tools import delete_user_preference
from app.core.database import get_db_connection, init_db
from app.finance.client import FireflyClient
from app.main import app
from fastapi.testclient import TestClient

MOCK_URL = "http://mock-firefly.local:18080"


@respx.mock
@pytest.mark.asyncio
async def test_client_categories_and_tags_pagination() -> None:
    """Verify list_categories and list_tags traverse pagination total_pages cleanly."""
    respx.get(f"{MOCK_URL}/api/v1/categories?page=1").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [{"attributes": {"name": "餐飲"}}, {"attributes": {"name": "交通"}}],
                "meta": {"pagination": {"total_pages": 2}},
            },
        )
    )
    respx.get(f"{MOCK_URL}/api/v1/categories?page=2").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [{"attributes": {"name": "娛樂"}}],
                "meta": {"pagination": {"total_pages": 2}},
            },
        )
    )
    respx.get(f"{MOCK_URL}/api/v1/tags?page=1").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [{"attributes": {"tag": "外食"}}, {"attributes": {"tag": "商務"}}],
                "meta": {"pagination": {"total_pages": 2}},
            },
        )
    )
    respx.get(f"{MOCK_URL}/api/v1/tags?page=2").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [{"attributes": {"tag": "旅遊"}}],
                "meta": {"pagination": {"total_pages": 2}},
            },
        )
    )

    client = FireflyClient(base_url=MOCK_URL, api_token="test-pat")
    cats = await client.list_categories()
    assert len(cats) == 3
    cat_names = [c["attributes"]["name"] for c in cats]
    assert cat_names == ["餐飲", "交通", "娛樂"]

    tags = await client.list_tags()
    assert tags == ["外食", "商務", "旅遊"]


@respx.mock
@pytest.mark.asyncio
async def test_create_transaction_omits_destination_for_cash_account() -> None:
    """Verify withdrawal with empty/cash destination omits destination_name key in JSON."""
    captured_bodies: list[dict[str, Any]] = []

    def handle_tx(request: httpx.Request) -> httpx.Response:
        captured_bodies.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"data": {"id": "123", "attributes": {}}})

    respx.post(f"{MOCK_URL}/api/v1/transactions").mock(side_effect=handle_tx)

    client = FireflyClient(base_url=MOCK_URL, api_token="test-pat")

    # 1. Withdrawal with "(Cash account)" -> destination_name omitted
    await client.create_transaction(
        {
            "transactions": [
                {
                    "type": "withdrawal",
                    "description": "午餐鍋貼",
                    "amount": "120.00",
                    "source_name": "CTBC Cash",
                    "destination_name": "(Cash account)",
                    "tags": ["外食"],
                }
            ]
        }
    )
    assert len(captured_bodies) == 1
    sp1 = captured_bodies[0]["transactions"][0]
    assert "destination_name" not in sp1
    assert sp1["tags"] == ["外食"]

    # 2. Withdrawal with empty string destination -> destination_name omitted
    await client.create_transaction(
        {
            "transactions": [
                {
                    "type": "withdrawal",
                    "description": "超商咖啡",
                    "amount": "45.00",
                    "source_name": "CTBC Cash",
                    "destination_name": "",
                    "tags": [],
                }
            ]
        }
    )
    assert len(captured_bodies) == 2
    sp2 = captured_bodies[1]["transactions"][0]
    assert "destination_name" not in sp2
    assert "tags" not in sp2  # empty tags omitted

    # 3. Transfer maintains both destination_name and source_name
    await client.create_transaction(
        {
            "transactions": [
                {
                    "type": "transfer",
                    "description": "轉帳",
                    "amount": "500.00",
                    "source_name": "CTBC Cash",
                    "destination_name": "Revolut EUR",
                }
            ]
        }
    )
    sp3 = captured_bodies[2]["transactions"][0]
    assert sp3["destination_name"] == "Revolut EUR"
    assert sp3["source_name"] == "CTBC Cash"


@respx.mock
def test_draft_with_tags_and_unknown_category_reset(isolated_test_env: Path) -> None:
    """Verify draft creation resets unknown category to empty string and supports tags."""
    respx.get(f"{MOCK_URL}/api/v1/accounts").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "1", "attributes": {"name": "CTBC Cash", "currency_code": "TWD", "active": True}}]},
        )
    )
    respx.get(f"{MOCK_URL}/api/v1/currencies").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "1", "attributes": {"code": "TWD", "name": "TWD", "symbol": "NT$", "enabled": True}}]},
        )
    )
    respx.get(f"{MOCK_URL}/api/v1/categories").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"attributes": {"name": "餐飲"}}], "meta": {"pagination": {"total_pages": 1}}},
        )
    )
    respx.get(f"{MOCK_URL}/api/v1/tags").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"attributes": {"tag": "外食"}}], "meta": {"pagination": {"total_pages": 1}}},
        )
    )
    respx.post(f"{MOCK_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json={"data": {"id": "881", "attributes": {}}})
    )
    respx.get(f"{MOCK_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    respx.get(f"{MOCK_URL}/api/v1/available-budgets").mock(
        return_value=httpx.Response(200, json={"data": []})
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={"firefly_base_url": MOCK_URL, "firefly_api_token": "mock-pat"},
        )

        # Create draft with unknown category "亂填分類" and unknown tag "未知tag"
        draft_res = client.post(
            "/api/v1/finance/drafts",
            json={
                "title": "鍋貼",
                "amount": 95,
                "category": "亂填分類",
                "tags": ["外食", "未知tag"],
                "source_name": "CTBC Cash",
            },
        )
        assert draft_res.status_code == 201
        d = draft_res.json()
        assert d["category"] == ""  # Reset to empty string
        assert d["tags"] == ["外食"]  # Unknown tag filtered out
        assert len(d["validation_warnings"]) >= 1

        # Confirm draft with valid category override
        confirm_res = client.post(
            f"/api/v1/finance/drafts/{d['id']}/confirm",
            json={"category": "餐飲", "tags": ["外食"]},
        )
        assert confirm_res.status_code == 200
        conf = confirm_res.json()
        assert conf["status"] == "confirmed"
        assert conf["category"] == "餐飲"
        assert conf["tags"] == ["外食"]


def test_l1_profile_fact_patch_and_delete_api(isolated_test_env: Path) -> None:
    """Verify PATCH /api/v1/agent/memory/profile/{id} updates value/history and DELETE removes it."""
    with TestClient(app) as client:
        # 1. Create a fact
        created = client.post(
            "/api/v1/agent/memory/profile",
            json={"category": "finance", "fact_key": "food_account", "fact_value": "Cash Wallet"},
        ).json()
        fact_id = created["id"]
        assert created["previous_value"] is None

        # 2. Patch fact -> records previous_value
        patch_res = client.patch(
            f"/api/v1/agent/memory/profile/{fact_id}",
            json={"fact_value": "CTBC Visa Card", "category": "payment"},
        )
        assert patch_res.status_code == 200
        patched = patch_res.json()
        assert patched["fact_value"] == "CTBC Visa Card"
        assert patched["previous_value"] == "Cash Wallet"
        assert patched["category"] == "payment"

        # 3. Patch non-existent -> 404
        assert client.patch("/api/v1/agent/memory/profile/9999", json={"fact_value": "x"}).status_code == 404

        # 4. Delete fact -> 204
        del_res = client.delete(f"/api/v1/agent/memory/profile/{fact_id}")
        assert del_res.status_code == 204
        assert client.delete(f"/api/v1/agent/memory/profile/{fact_id}").status_code == 404
        assert client.get("/api/v1/agent/memory/profile").json() == []


@pytest.mark.asyncio
async def test_delete_user_preference_tool(isolated_test_env: Path) -> None:
    """Verify delete_user_preference tool deletes exact fact_key and gives available keys on miss."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO user_profile_facts (category, fact_key, fact_value, updated_at)
            VALUES ('finance', 'default_account', 'CTBC Cash', datetime('now'))
            """
        )
        await db.commit()

        # 1. Non-existent key returns not_found + available_fact_keys
        miss = await delete_user_preference(db, fact_key="wrong_key")
        assert miss["status"] == "not_found"
        assert "default_account" in miss["available_fact_keys"]

        # 2. Exact key deletion succeeds
        hit = await delete_user_preference(db, fact_key="default_account")
        assert hit["status"] == "deleted"
        assert hit["fact_key"] == "default_account"

        # 3. Re-verify empty
        cur = await db.execute("SELECT COUNT(*) AS cnt FROM user_profile_facts")
        assert int((await cur.fetchone())["cnt"]) == 0
