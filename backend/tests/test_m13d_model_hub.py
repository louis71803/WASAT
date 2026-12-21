"""Tests for Milestone 13D: Unified AI Provider Pool & Five-Role Model Routing Hub."""

from pathlib import Path

import httpx
import pytest
import respx
from app.agent.semantic_config import resolve_embedding_endpoint
from app.core.database import get_db_connection, init_db
from app.llm.factory import get_llm_client_for_role, set_llm_client_override
from app.llm.roles import resolve_role_endpoint
from app.main import app
from fastapi.testclient import TestClient


@pytest.mark.asyncio
async def test_single_provider_multi_model_assignment(isolated_test_env: Path) -> None:
    """One provider with 12 cached models serves all 5 roles with shared connection + model override."""
    set_llm_client_override(None)
    twelve_models = [
        "wasat-chat",
        "wasat-fast",
        "model-03",
        "model-04",
        "model-05",
        "model-06",
        "model-07",
        "model-08",
        "wasat-embed",
        "wasat-vision",
        "wasat-decision",
        "model-12",
    ]

    with TestClient(app) as client:
        prov_resp = client.post(
            "/api/v1/settings/providers",
            json={
                "name": "Local LiteLLM Proxy",
                "provider_mode": "openai_compatible",
                "base_url": "http://127.0.0.1:8989/v1",
                "api_key": "sk-litellm-unified-1234",
                "default_model": "wasat-chat",
                "cached_models": twelve_models,
                "is_active": True,
            },
        )
        assert prov_resp.status_code == 201
        prov_id = prov_resp.json()["id"]
        assert len(prov_resp.json()["cached_models"]) == 12

        put_resp = client.put(
            "/api/v1/settings/model-roles",
            json={
                "chat": {"provider_id": prov_id, "model": "wasat-chat"},
                "worker": {"provider_id": None, "model": "wasat-fast"},
                "embedding": {"provider_id": None, "model": "wasat-embed"},
                "vision": {"provider_id": None, "model": "wasat-vision"},
                "decision": {"provider_id": None, "model": "wasat-decision"},
            },
        )
        assert put_resp.status_code == 200
        body = put_resp.json()
        assert body["chat"]["effective_model"] == "wasat-chat"
        assert body["worker"]["provider_id"] is None
        assert body["worker"]["effective_provider_id"] == prov_id
        assert body["worker"]["effective_model"] == "wasat-fast"
        assert body["embedding"]["effective_model"] == "wasat-embed"
        assert body["vision"]["effective_model"] == "wasat-vision"
        assert body["decision"]["effective_model"] == "wasat-decision"
        assert body["decision"]["configured"] is True

    async with get_db_connection(isolated_test_env) as db:
        worker_client = await get_llm_client_for_role(db, "worker")
        assert getattr(worker_client, "base_url", "") == "http://127.0.0.1:8989/v1"
        assert getattr(worker_client, "secret_val", "") == "sk-litellm-unified-1234"
        assert getattr(worker_client, "model", "") == "wasat-fast"

        emb_ep = await resolve_role_endpoint(db, "embedding")
        assert emb_ep.base_url == "http://127.0.0.1:8989/v1"
        assert emb_ep.api_key == "sk-litellm-unified-1234"
        assert emb_ep.model == "wasat-embed"

        sem_url, sem_key, sem_model = await resolve_embedding_endpoint(db)
        assert (sem_url, sem_key, sem_model) == (
            "http://127.0.0.1:8989/v1",
            "sk-litellm-unified-1234",
            "wasat-embed",
        )


@pytest.mark.asyncio
async def test_cross_provider_mixing(isolated_test_env: Path) -> None:
    """Chat on Provider A and Embedding on Provider B resolve separate URLs and decrypted API keys."""
    set_llm_client_override(None)
    with TestClient(app) as client:
        prov_a = client.post(
            "/api/v1/settings/providers",
            json={
                "name": "Vendor A Chat",
                "provider_mode": "openai_compatible",
                "base_url": "https://vendor-a.example.com/v1",
                "api_key": "sk-vendor-a-secret-1111",
                "default_model": "deepseek-chat",
                "cached_models": ["deepseek-chat"],
                "is_active": True,
            },
        ).json()
        prov_b = client.post(
            "/api/v1/settings/providers",
            json={
                "name": "Vendor B Embed",
                "provider_mode": "openai_compatible",
                "base_url": "https://vendor-b.example.com/v1",
                "api_key": "sk-vendor-b-secret-2222",
                "default_model": "text-embedding-3-small",
                "cached_models": ["text-embedding-3-small"],
                "is_active": False,
            },
        ).json()

        upd = client.put(
            "/api/v1/settings/model-roles",
            json={
                "chat": {"provider_id": prov_a["id"], "model": "deepseek-chat"},
                "embedding": {"provider_id": prov_b["id"], "model": "text-embedding-3-small"},
            },
        )
        assert upd.status_code == 200

    async with get_db_connection(isolated_test_env) as db:
        chat_ep = await resolve_role_endpoint(db, "chat")
        emb_ep = await resolve_role_endpoint(db, "embedding")
        assert chat_ep.base_url == "https://vendor-a.example.com/v1"
        assert chat_ep.api_key == "sk-vendor-a-secret-1111"
        assert chat_ep.model == "deepseek-chat"
        assert emb_ep.base_url == "https://vendor-b.example.com/v1"
        assert emb_ep.api_key == "sk-vendor-b-secret-2222"
        assert emb_ep.model == "text-embedding-3-small"


@pytest.mark.asyncio
async def test_legacy_keys_smooth_migration(isolated_test_env: Path) -> None:
    """Legacy worker_provider_id / embedding_provider_id / embedding_model migrate seamlessly."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active)
            VALUES
              ('Main Cloud', 'openai_compatible', 'http://127.0.0.1:8001/v1', '', 'main-chat', 1),
              ('Legacy Worker', 'openai_compatible', 'http://127.0.0.1:8002/v1', '', 'fast-worker', 0),
              ('Legacy Embed', 'openai_compatible', 'http://127.0.0.1:8003/v1', '', 'embed-default', 0)
            """
        )
        w_id = int((await (await db.execute("SELECT id FROM llm_providers WHERE name = 'Legacy Worker'")).fetchone())["id"])
        e_id = int((await (await db.execute("SELECT id FROM llm_providers WHERE name = 'Legacy Embed'")).fetchone())["id"])
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret)
            VALUES ('worker_provider_id', ?, 0),
                   ('embedding_provider_id', ?, 0),
                   ('embedding_model', 'bge-m3', 0)
            """,
            (str(w_id), str(e_id)),
        )
        await db.commit()

    with TestClient(app) as client:
        resp = client.get("/api/v1/settings/model-roles")
        assert resp.status_code == 200
        data = resp.json()
        assert data["worker"]["provider_id"] == w_id
        assert data["worker"]["effective_provider_name"] == "Legacy Worker"
        assert data["worker"]["effective_model"] == "fast-worker"
        assert data["embedding"]["provider_id"] == e_id
        assert data["embedding"]["effective_provider_name"] == "Legacy Embed"
        assert data["embedding"]["effective_model"] == "bge-m3"


@respx.mock
def test_per_role_connection_probes_and_unsaved_overrides(isolated_test_env: Path) -> None:
    """POST /model-roles/{role}/test probes /embeddings (dimensions) and /models (latency_ms) with overrides."""
    set_llm_client_override(None)
    embed_route = respx.post("http://127.0.0.1:8989/v1/embeddings").mock(
        return_value=httpx.Response(
            200,
            json={"object": "list", "data": [{"index": 0, "embedding": [0.1] * 768}]},
        )
    )
    chat_route = respx.post("http://127.0.0.1:8989/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={"id": "cmpl-1", "choices": [{"message": {"role": "assistant", "content": "ok"}}]},
        )
    )
    systemone_route = respx.post("http://127.0.0.1:8989/v1/systemone").mock(
        return_value=httpx.Response(
            200,
            json={"answers": {"is_expense": {"noul": 0.96}}},
        )
    )

    with TestClient(app) as client:
        prov = client.post(
            "/api/v1/settings/providers",
            json={
                "name": "Local Proxy",
                "provider_mode": "openai_compatible",
                "base_url": "http://127.0.0.1:8989/v1",
                "api_key": "",
                "default_model": "wasat-chat",
                "cached_models": ["wasat-chat", "wasat-fast", "wasat-embed", "wasat-vision", "wasat-decision"],
                "is_active": True,
            },
        ).json()

        # Inline probe BEFORE saving roles
        emb_test = client.post(
            "/api/v1/settings/model-roles/embedding/test",
            json={"provider_id": prov["id"], "model": "wasat-embed"},
        )
        assert emb_test.status_code == 200
        eb = emb_test.json()
        assert eb["ok"] is True
        assert eb["dimensions"] == 768
        assert eb["model"] == "wasat-embed"
        assert eb["latency_ms"] >= 0
        assert embed_route.call_count == 1

        for role_name, model_name in (
            ("worker", "wasat-fast"),
            ("vision", "wasat-vision"),
            ("decision", "wasat-decision"),
        ):
            r = client.post(
                f"/api/v1/settings/model-roles/{role_name}/test",
                json={"provider_id": None, "model": model_name},
            )
            assert r.status_code == 200
            rb = r.json()
            assert rb["ok"] is True
            assert rb["role"] == role_name
            assert rb["model"] == model_name
            assert rb["dimensions"] is None
            assert rb["latency_ms"] >= 0
        assert chat_route.call_count == 2
        assert systemone_route.call_count == 1


def test_unconfigured_decision_and_empty_worker_vision_fallback(isolated_test_env: Path) -> None:
    """Unassigned decision reports configured=False; empty worker & vision inherit chat model."""
    set_llm_client_override(None)
    with TestClient(app) as client:
        client.post(
            "/api/v1/settings/providers",
            json={
                "name": "Primary Proxy",
                "provider_mode": "openai_compatible",
                "base_url": "http://127.0.0.1:8989/v1",
                "api_key": "",
                "default_model": "wasat-main",
                "cached_models": ["wasat-main"],
                "is_active": True,
            },
        )
        roles = client.get("/api/v1/settings/model-roles").json()
        assert roles["decision"]["configured"] is False
        assert roles["decision"]["effective_model"] == ""
        assert roles["worker"]["inherits_chat"] is True
        assert roles["worker"]["effective_model"] == "wasat-main"
        assert roles["vision"]["inherits_chat"] is True
        assert roles["vision"]["effective_model"] == "wasat-main"

        dec_probe = client.post("/api/v1/settings/model-roles/decision/test")
        assert dec_probe.status_code == 200
        assert dec_probe.json()["ok"] is False
