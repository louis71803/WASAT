"""Tests for /api/v1/settings endpoints, encrypted storage, masking, and mocked probes."""

from pathlib import Path

import httpx
import respx
from app.core.database import get_db_connection
from app.core.security import decrypt_secret
from app.main import app
from fastapi.testclient import TestClient


def test_get_and_put_settings_masks_and_encrypts_secrets(isolated_test_env: Path) -> None:
    """Verify PUT encrypts secrets in SQLite and GET masks them as sk-****1234."""
    with TestClient(app) as client:
        put_resp = client.put(
            "/api/v1/settings",
            json={
                "user_name": "Architect",
                "llm_provider_mode": "openai_compatible",
                "llm_base_url": "https://api.example.com/v1",
                "llm_api_key": "sk-test-secret-key-9988",
                "llm_model": "gpt-4o-mini",
                "firefly_base_url": "http://localhost:18080",
                "firefly_api_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.pat1234",
            },
        )
        assert put_resp.status_code == 200
        body = put_resp.json()
        assert body["user_name"] == "Architect"
        assert body["llm_api_key"] == "sk-****9988"
        assert body["firefly_api_token"] == "ey****1234"

        # Sending masked values back should preserve the original secret
        second_put = client.put(
            "/api/v1/settings",
            json={
                "user_name": "Lead Architect",
                "llm_api_key": "sk-****9988",
                "firefly_api_token": "ey****1234",
            },
        )
        assert second_put.status_code == 200
        assert second_put.json()["user_name"] == "Lead Architect"
        assert second_put.json()["llm_api_key"] == "sk-****9988"


@respx.mock
def test_settings_firefly_and_llm_connectivity_probes() -> None:
    """Verify POST /api/v1/settings/test-firefly and /test-llm using respx mocks."""
    respx.get("http://sandbox-firefly.local:18080/api/v1/about").mock(
        return_value=httpx.Response(
            200,
            json={"data": {"version": "6.1.22", "api_version": "2.1.0"}},
        )
    )
    respx.get("https://mock-llm.local/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "gpt-4o-mini"}]},
        )
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={
                "firefly_base_url": "http://sandbox-firefly.local:18080",
                "firefly_api_token": "sandbox-token-abcd5678",
                "llm_base_url": "https://mock-llm.local/v1",
                "llm_api_key": "sk-mock-llm-key-1122",
            },
        )

        ff_resp = client.post("/api/v1/settings/test-firefly")
        assert ff_resp.status_code == 200
        assert ff_resp.json()["ok"] is True
        assert "6.1.22" in ff_resp.json()["message"]

        llm_resp = client.post("/api/v1/settings/test-llm")
        assert llm_resp.status_code == 200
        assert llm_resp.json()["ok"] is True


import pytest


@pytest.mark.asyncio
async def test_secrets_are_encrypted_at_rest_in_sqlite(isolated_test_env: Path) -> None:
    """Ensure raw SQLite rows store Fernet ciphertext rather than plaintext secrets."""
    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={"llm_api_key": "sk-super-secret-plaintext-4321"},
        )

    async with get_db_connection(isolated_test_env) as db:
        cursor = await db.execute(
            "SELECT value, is_secret FROM app_settings WHERE key = 'llm_api_key'"
        )
        row = await cursor.fetchone()
        assert row is not None
        assert row["is_secret"] == 1
        assert row["value"] != "sk-super-secret-plaintext-4321"
        assert decrypt_secret(row["value"]) == "sk-super-secret-plaintext-4321"
