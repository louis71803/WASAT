"""Tests for /api/v1/settings, named providers, /fetch-models, LiteLLM YAML import, and local no-key."""

from pathlib import Path

import httpx
import pytest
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
                "llm_api_key": "sk-tes…9988",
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
                "llm_api_key": "mock-key-value-1122",
            },
        )

        ff_resp = client.post("/api/v1/settings/test-firefly")
        assert ff_resp.status_code == 200
        assert ff_resp.json()["ok"] is True
        assert "6.1.22" in ff_resp.json()["message"]

        llm_resp = client.post("/api/v1/settings/test-llm")
        assert llm_resp.status_code == 200
        assert llm_resp.json()["ok"] is True


@respx.mock
def test_local_no_key_inline_probe_and_fetch_models() -> None:
    """Verify local Ollama / LiteLLM Proxy requires no API key and parses /v1/models JSON."""
    respx.get("http://localhost:11434/v1/models").mock(
        return_value=httpx.Response(
            200,
            json={
                "object": "list",
                "data": [
                    {"id": "llama3.1:8b", "object": "model"},
                    {"id": "qwen2.5:14b", "object": "model"},
                ],
            },
        )
    )

    with TestClient(app) as client:
        # 1. Inline test-llm with empty api_key against localhost:11434 (must NOT fail on missing key)
        probe_resp = client.post(
            "/api/v1/settings/test-llm",
            json={
                "provider_mode": "openai_compatible",
                "base_url": "http://localhost:11434/v1",
                "api_key": "",
                "model": "llama3.1:8b",
            },
        )
        assert probe_resp.status_code == 200
        assert probe_resp.json()["ok"] is True

        # 2. Fetch models from Ollama endpoint
        fetch_resp = client.post(
            "/api/v1/settings/providers/fetch-models",
            json={"base_url": "http://localhost:11434/v1", "api_key": ""},
        )
        assert fetch_resp.status_code == 200
        fetch_data = fetch_resp.json()
        assert fetch_data["ok"] is True
        assert fetch_data["models"] == ["llama3.1:8b", "qwen2.5:14b"]


def test_named_providers_crud_activation_and_litellm_yaml_import() -> None:
    """Verify named provider CRUD, switching active provider, and LiteLLM config.yaml import."""
    yaml_sample = """
model_list:
  - model_name: gemini-4-argon
    litellm_params:
      model: openai/gemini-4-argon
      api_base: https://example.com/v1
  - model_name: claude-4-sonnet
    litellm_params:
      model: anthropic/claude-4-sonnet
general_settings:
  master_key: sk-litellm-proxy-9999
"""
    with TestClient(app) as client:
        # 1. Create a local Ollama provider
        p1 = client.post(
            "/api/v1/settings/providers",
            json={
                "name": "Local Ollama",
                "provider_mode": "openai_compatible",
                "base_url": "http://localhost:11434/v1",
                "api_key": "",
                "default_model": "llama3.1:8b",
                "is_active": True,
            },
        )
        assert p1.status_code == 201
        p1_id = p1.json()["id"]

        # 2. Import LiteLLM config.yaml
        imp_resp = client.post(
            "/api/v1/settings/providers/import-litellm-yaml",
            json={
                "name": "My LiteLLM Proxy",
                "base_url": "http://127.0.0.1:8989/v1",
                "yaml_content": yaml_sample,
                "activate": True,
            },
        )
        assert imp_resp.status_code == 200
        imp_data = imp_resp.json()
        assert imp_data["name"] == "My LiteLLM Proxy"
        assert imp_data["is_active"] is True
        assert imp_data["default_model"] == "gemini-4-argon"
        assert imp_data["cached_models"] == ["gemini-4-argon", "claude-4-sonnet"]
        assert imp_data["api_key_masked"] == "sk-****9999"

        # 3. Verify global settings synced with active provider
        global_s = client.get("/api/v1/settings").json()
        assert global_s["llm_base_url"] == "http://127.0.0.1:8989/v1"
        assert global_s["llm_model"] == "gemini-4-argon"

        # 4. Switch back to Local Ollama
        act_resp = client.post(f"/api/v1/settings/providers/{p1_id}/activate")
        assert act_resp.status_code == 200
        assert act_resp.json()["is_active"] is True
        global_s2 = client.get("/api/v1/settings").json()
        assert global_s2["llm_base_url"] == "http://localhost:11434/v1"
        assert global_s2["llm_model"] == "llama3.1:8b"


@pytest.mark.asyncio
async def test_secrets_are_encrypted_at_rest_in_sqlite(isolated_test_env: Path) -> None:
    """Ensure raw SQLite rows store Fernet ciphertext rather than plaintext secrets."""
    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={"llm_api_key": "sk-sup…4321"},
        )

    async with get_db_connection(isolated_test_env) as db:
        cursor = await db.execute(
            "SELECT value, is_secret FROM app_settings WHERE key = 'llm_api_key'"
        )
        row = await cursor.fetchone()
        assert row is not None
        assert row["is_secret"] == 1
        assert row["value"] != "sk-sup…4321"
        assert decrypt_secret(row["value"]) == "sk-sup…4321"
