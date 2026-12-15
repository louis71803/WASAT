"""Tests for Milestone 11B: Optional L2 Semantic Vector Memory (Hybrid RRF + Auto-Recall)."""

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from app.agent.conversations import delete_conversation
from app.agent.hybrid_search import hybrid_search_memories
from app.agent.loop import stream_agent_chat
from app.agent.semantic_config import (
    get_semantic_runtime_config,
    resolve_embedding_endpoint,
)
from app.agent.vector_memory import (
    bind_vector_memory_events,
    index_single_memory,
    wait_pending_index_tasks,
)
from app.core.database import get_db_connection, init_db
from app.diary.schemas import DiaryEntryCreate
from app.diary.service import create_diary_entry, delete_diary_entry
from app.llm.base import LLMChunk, LLMResponse
from app.llm.factory import set_llm_client_override
from app.main import app
from fastapi.testclient import TestClient


class SpyLLM:
    """Mock LLM capturing exact prompt messages sent to chat()."""

    def __init__(self, reply: str = "好的，我已經記下來並幫你整理完畢了！") -> None:
        self.reply = reply
        self.captured: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.captured.append([dict(m) for m in messages])
        return LLMResponse(content=self.reply, tool_calls=[], model="mock-llm")

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        resp = await self.chat(messages, tools=tools, temperature=temperature)
        yield LLMChunk(delta_text=resp.content, tool_calls=[], finish_reason="stop")

    async def test_connection(self) -> tuple[bool, str]:
        return True, "OK"


def _semantic_vector_for_text(text: str, dim: int = 4) -> list[float]:
    """Deterministic toy semantic embedder grouping workout/injury vs coffee/food topics."""
    if any(k in text for k in ("臥推", "右肩", "很卡", "重訓", "拉傷", "痠痛")):
        base = [0.95, 0.25, 0.05, 0.0]
    elif any(k in text for k in ("拿鐵", "咖啡", "早餐", "早午餐")):
        base = [0.05, 0.95, 0.2, 0.0]
    elif any(k in text for k in ("京都", "旅行", "機票", "賞楓")):
        base = [0.0, 0.1, 0.98, 0.15]
    else:
        base = [0.0, 0.0, 0.1, 0.99]
    if dim == 4:
        return base
    return (base + [0.1] * dim)[:dim]


def _make_embed_response(request: httpx.Request, dim: int = 4) -> httpx.Response:
    body = json.loads(request.content.decode("utf-8"))
    raw_inputs = body.get("input", [])
    inputs = [raw_inputs] if isinstance(raw_inputs, str) else list(raw_inputs)
    data = [
        {"index": i, "embedding": _semantic_vector_for_text(str(txt), dim=dim)}
        for i, txt in enumerate(inputs)
    ]
    return httpx.Response(200, json={"object": "list", "data": data, "model": body.get("model")})


@respx.mock
@pytest.mark.asyncio
async def test_dual_mode_config_mask_protection_and_local_no_key(isolated_test_env: Path) -> None:
    """Verify shared provider mode, custom mode strict mask protection, and keyless local endpoint."""
    with TestClient(app) as client:
        # 1. Create a named provider (LiteLLM Proxy)
        prov = client.post(
            "/api/v1/settings/providers",
            json={
                "name": "Local LiteLLM",
                "provider_mode": "openai_compatible",
                "base_url": "http://127.0.0.1:8989/v1",
                "api_key": "sk-litellm-secret-9999",
                "default_model": "gpt-4o-mini",
                "cached_models": ["gpt-4o-mini", "wasat-embed"],
                "is_active": True,
            },
        )
        assert prov.status_code == 201
        prov_id = prov.json()["id"]

        # Configure provider mode
        cfg_resp = client.put(
            "/api/v1/agent/memory/semantic/config",
            json={
                "enabled": True,
                "source_mode": "provider",
                "provider_id": prov_id,
                "embedding_model": "wasat-embed",
            },
        )
        assert cfg_resp.status_code == 200
        assert cfg_resp.json()["source_mode"] == "provider"

        async with get_db_connection(isolated_test_env) as db:
            url, key, model = await resolve_embedding_endpoint(db)
            assert url == "http://127.0.0.1:8989/v1"
            assert key == "sk-litellm-secret-9999"
            assert model == "wasat-embed"

        # 2. Switch to custom mode with secret key, then verify masked/blank inputs NEVER overwrite it
        st1 = client.put(
            "/api/v1/agent/memory/semantic/config",
            json={
                "source_mode": "custom",
                "custom_base_url": "https://api.example.com/v1",
                "custom_api_key": "  sk-custom-real-5678  ",
                "embedding_model": "text-embedding-3-small",
            },
        ).json()
        assert st1["custom_api_key_masked"] == "sk-****5678"

        for bad_secret in ("", "   ", "sk-****5678", "****", "••••••••"):
            client.put(
                "/api/v1/agent/memory/semantic/config",
                json={"custom_api_key": bad_secret},
            )
            async with get_db_connection(isolated_test_env) as db:
                cfg = await get_semantic_runtime_config(db)
                assert cfg.custom_api_key == "sk-custom-real-5678"

        # 3. Local endpoint with empty api_key passes with 'local-no-key' and probes successfully
        probe_route = respx.post("http://localhost:11434/v1/embeddings").mock(
            side_effect=lambda req: _make_embed_response(req, dim=4)
        )
        test_resp = client.post(
            "/api/v1/agent/memory/semantic/test",
            json={
                "source_mode": "custom",
                "custom_base_url": "http://localhost:11434",
                "custom_api_key": "",
                "embedding_model": "nomic-embed-text",
            },
        )
        assert test_resp.status_code == 200
        body = test_resp.json()
        assert body["ok"] is True
        assert body["dimensions"] == 4
        assert probe_route.call_count == 1
        assert probe_route.calls[0].request.headers["authorization"] == "Bearer local-no-key"


@respx.mock
@pytest.mark.asyncio
async def test_index_filtering_and_cleanup_on_delete(isolated_test_env: Path) -> None:
    """Verify <8 char & tool messages are skipped; >=8 char chats & diaries index and clean on delete."""
    await init_db(isolated_test_env)
    bind_vector_memory_events()
    respx.post("http://127.0.0.1:8989/v1/embeddings").mock(
        side_effect=lambda req: _make_embed_response(req, dim=4)
    )

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret)
            VALUES ('semantic_memory_enabled', 'true', 0),
                   ('embedding_source_mode', 'custom', 0),
                   ('embedding_custom_base_url', 'http://127.0.0.1:8989/v1', 0),
                   ('embedding_model', 'wasat-embed', 0)
            """
        )
        conv_cur = await db.execute(
            "INSERT INTO conversations (title, channel) VALUES ('Test Conv', 'web')"
        )
        conv_id = conv_cur.lastrowid or 1

        short_id = (
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '早安喔')",
                (conv_id,),
            )
        ).lastrowid or 1
        tool_id = (
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'tool', '{\"status\":\"ok\",\"long_payload\":123456}')",
                (conv_id,),
            )
        ).lastrowid or 2
        long_id = (
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '今天早上喝了一杯超好喝的燕麥奶拿鐵')",
                (conv_id,),
            )
        ).lastrowid or 3
        await db.commit()

        assert await index_single_memory(db, "message", short_id) is False
        assert await index_single_memory(db, "message", tool_id) is False
        assert await index_single_memory(db, "message", long_id) is True

        diary = await create_diary_entry(
            db,
            DiaryEntryCreate(
                entry_date="2026-12-15",
                title="胸推訓練紀錄",
                content="今天做啞鈴臥推時右肩很卡，熱身要做足。",
            ),
        )
        await wait_pending_index_tasks()

        rows = await (await db.execute("SELECT source_type, source_id FROM memory_embeddings")).fetchall()
        pairs = {(str(r["source_type"]), int(r["source_id"])) for r in rows}
        assert ("message", long_id) in pairs
        assert ("diary", diary.id) in pairs
        assert ("message", short_id) not in pairs
        assert ("message", tool_id) not in pairs

        # Deleting conversation and diary cleans corresponding embeddings
        assert await delete_conversation(db, conv_id) is True
        assert await delete_diary_entry(db, diary.id) is True
        await wait_pending_index_tasks()

        rem = await (await db.execute("SELECT COUNT(*) AS cnt FROM memory_embeddings")).fetchone()
        assert rem is not None and int(rem["cnt"]) == 0


@respx.mock
@pytest.mark.asyncio
async def test_pure_semantic_hit_and_hybrid_rrf_ranking(isolated_test_env: Path) -> None:
    """Verify zero-keyword-overlap semantic recall and hybrid RRF boosting."""
    await init_db(isolated_test_env)
    bind_vector_memory_events()
    respx.post("http://127.0.0.1:8989/v1/embeddings").mock(
        side_effect=lambda req: _make_embed_response(req, dim=4)
    )

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret)
            VALUES ('semantic_memory_enabled', 'true', 0),
                   ('embedding_source_mode', 'custom', 0),
                   ('embedding_custom_base_url', 'http://127.0.0.1:8989/v1', 0),
                   ('embedding_model', 'wasat-embed', 0)
            """
        )
        conv_id = (
            await db.execute("INSERT INTO conversations (title, channel) VALUES ('健身', 'web')")
        ).lastrowid or 1
        # Pure semantic target (diary): zero literal overlap with '重訓哪裡拉傷痠痛'
        diary = await create_diary_entry(
            db,
            DiaryEntryCreate(
                entry_date="2026-12-10",
                title="週四訓練",
                content="臥推右肩很卡，最後兩組降重量完成。",
            ),
        )
        # Unrelated diary
        await create_diary_entry(
            db,
            DiaryEntryCreate(
                entry_date="2026-12-11",
                title="京都賞楓計畫",
                content="已經看好了京都秋季機票與賞楓行程。",
            ),
        )
        await db.commit()
        await wait_pending_index_tasks()

        # 1. Pure semantic query: no shared characters with '臥推右肩很卡'
        sem_hits = await hybrid_search_memories(db, "重訓哪裡拉傷痠痛", limit=5)
        assert len(sem_hits) >= 1
        top = sem_hits[0]
        assert top.source_type == "diary"
        assert top.message_id == diary.id
        assert top.match_type == "semantic"
        assert top.similarity is not None and top.similarity >= 0.9

        # 2. Add a hybrid message containing literal '重訓痠痛' + workout semantic vector
        hybrid_msg_id = (
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '昨天重訓痠痛到不行，右肩整個舉不起來')",
                (conv_id,),
            )
        ).lastrowid or 1
        await db.commit()
        assert await index_single_memory(db, "message", hybrid_msg_id) is True

        hybrid_hits = await hybrid_search_memories(db, "重訓痠痛", limit=5)
        assert len(hybrid_hits) >= 2
        assert hybrid_hits[0].source_type == "message"
        assert hybrid_hits[0].message_id == hybrid_msg_id
        assert hybrid_hits[0].match_type == "hybrid"


@respx.mock
def test_model_switch_dimension_guard_and_full_rebuild() -> None:
    """Verify stale model/dimension vectors never crash search, report mismatch, and rebuild cleanly."""
    current_dim = {"val": 4}
    respx.post("http://127.0.0.1:8989/v1/embeddings").mock(
        side_effect=lambda req: _make_embed_response(req, dim=current_dim["val"])
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/agent/memory/semantic/config",
            json={
                "enabled": True,
                "source_mode": "custom",
                "custom_base_url": "http://127.0.0.1:8989/v1",
                "embedding_model": "embed-v1",
            },
        )
        client.post(
            "/api/v1/diary",
            json={
                "entry_date": "2026-12-14",
                "title": "早餐記錄",
                "content": "早上買了熱拿鐵和可頌，味道很棒。",
            },
        )
        r1 = client.post("/api/v1/agent/memory/semantic/reindex", json={"full_rebuild": False})
        assert r1.status_code == 200
        assert r1.json()["indexed_diaries"] == 1

        # Switch to a new model with 6 dimensions
        current_dim["val"] = 6
        st_mismatch = client.put(
            "/api/v1/agent/memory/semantic/config",
            json={"embedding_model": "embed-v2-6d"},
        ).json()
        assert st_mismatch["mismatched_count"] == 1

        # Search does NOT crash despite 4d rows in DB while query is 6d
        search_resp = client.get("/api/v1/agent/memory/search?q=咖啡早午餐")
        assert search_resp.status_code == 200

        # Full rebuild aligns all vectors to new model + new dimension
        r2 = client.post("/api/v1/agent/memory/semantic/reindex", json={"full_rebuild": True})
        assert r2.status_code == 200
        assert r2.json()["indexed_diaries"] == 1

        st_aligned = client.get("/api/v1/agent/memory/semantic/status").json()
        assert st_aligned["mismatched_count"] == 0
        assert st_aligned["indexed_diaries"] == 1

        # Clear index endpoint works
        cleared = client.delete("/api/v1/agent/memory/semantic/index").json()
        assert cleared["deleted"] == 1


@respx.mock
@pytest.mark.asyncio
async def test_auto_recall_toggle_exclusion_and_graceful_degradation(isolated_test_env: Path) -> None:
    """Verify auto-recall toggle, min_score & recent-40 exclusion, and 500/timeout graceful degradation."""
    await init_db(isolated_test_env)
    bind_vector_memory_events()
    embed_route = respx.post("http://127.0.0.1:8989/v1/embeddings").mock(
        side_effect=lambda req: _make_embed_response(req, dim=4)
    )

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret)
            VALUES ('semantic_memory_enabled', 'true', 0),
                   ('semantic_auto_recall_enabled', 'false', 0),
                   ('semantic_auto_recall_top_k', '2', 0),
                   ('semantic_auto_recall_min_score', '0.55', 0),
                   ('embedding_source_mode', 'custom', 0),
                   ('embedding_custom_base_url', 'http://127.0.0.1:8989/v1', 0),
                   ('embedding_model', 'wasat-embed', 0),
                   ('firefly_api_token', '', 0)
            """
        )
        # Historical conversation #1 (should be recalled)
        old_conv = (await db.execute("INSERT INTO conversations (title, channel) VALUES ('舊對話', 'web')")).lastrowid or 1
        old_msg = (
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '上次做槓鈴臥推時右肩很卡需要冰敷')",
                (old_conv,),
            )
        ).lastrowid or 1
        # Current conversation #2 with a recent message (must be excluded from auto-recall)
        cur_conv = (await db.execute("INSERT INTO conversations (title, channel) VALUES ('新對話', 'web')")).lastrowid or 2
        recent_msg = (
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '我今天重訓右肩也是有一點點卡卡的')",
                (cur_conv,),
            )
        ).lastrowid or 2
        await db.commit()

        assert await index_single_memory(db, "message", old_msg) is True
        assert await index_single_memory(db, "message", recent_msg) is True

        # 1. Auto-recall OFF -> System Prompt has NO recalled block
        spy = SpyLLM()
        set_llm_client_override(spy)
        async for _ in stream_agent_chat(db, "幫我查一下我以前重訓哪裡拉傷痠痛", conversation_id=cur_conv):
            pass
        assert "Recalled Relevant Memories" not in spy.captured[-1][0]["content"]

        # 2. Auto-recall ON -> injects old_msg from old_conv, excludes recent_msg in cur_conv
        await db.execute("UPDATE app_settings SET value = 'true' WHERE key = 'semantic_auto_recall_enabled'")
        await db.commit()
        async for _ in stream_agent_chat(db, "請問我之前重訓哪裡拉傷痠痛過？", conversation_id=cur_conv):
            pass
        sys_prompt = spy.captured[-1][0]["content"]
        assert "## Recalled Relevant Memories (Auto-Retrieved)" in sys_prompt
        assert "上次做槓鈴臥推時右肩很卡需要冰敷" in sys_prompt
        assert "我今天重訓右肩也是有一點點卡卡的" not in sys_prompt

        # 3. Embedding endpoint returns HTTP 500 -> chat still succeeds gracefully without raising
        embed_route.mock(return_value=httpx.Response(500, text="upstream down"))
        async for _ in stream_agent_chat(db, "今天重訓拉傷痠痛怎麼辦呢？", conversation_id=cur_conv):
            pass
        assert len(spy.captured) == 3
        assert "Recalled Relevant Memories" not in spy.captured[-1][0]["content"]
        cfg = await get_semantic_runtime_config(db)
        assert "500" in cfg.last_error

        # 4. Embedding endpoint times out -> chat still succeeds gracefully without raising
        embed_route.mock(side_effect=httpx.ReadTimeout("timed out"))
        async for _ in stream_agent_chat(db, "重訓拉傷痠痛到底要休息幾天？", conversation_id=cur_conv):
            pass
        assert len(spy.captured) == 4
        assert "Recalled Relevant Memories" not in spy.captured[-1][0]["content"]
        await wait_pending_index_tasks()
