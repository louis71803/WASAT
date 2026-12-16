"""Tests for Milestone 13B-2: two-stage safe forget, hash tombstones, people/policies CRUD, Markdown export, and dependency matrix."""

import ast
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.tombstones import is_blocked_by_tombstones
from app.agent.tools import dispatch_agent_tool
from app.core.database import get_db_connection, init_db
from app.llm.base import LLMResponse
from app.main import app
from app.memory_consolidation.dreamer import run_consolidation
from fastapi.testclient import TestClient


class _MockWorkerLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.call_count = 0

    async def chat(
        self,
        messages: list[dict[str, object]],
        tools: object = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.call_count += 1
        return LLMResponse(content=self.reply)


@pytest.mark.asyncio
async def test_two_stage_safe_forget_full_lifecycle_and_zero_plaintext(isolated_test_env: Path) -> None:
    """Verify read-only Stage 1, refusal on confirmed=False, full ID cleanup on confirmed=True, and zero plaintext in tombstones/plans."""
    await init_db(isolated_test_env)
    secret_topic = "機密代號赤壁"
    secret_kw = "周瑜計畫"

    async with get_db_connection(isolated_test_env) as db:
        await db.execute("INSERT INTO conversations (id, title, channel) VALUES (1, 'Daily', 'main')")
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', ?)",
            (f"今天討論了{secret_topic}與{secret_kw}的進度",),
        )
        await db.execute(
            "INSERT INTO diary_entries (entry_date, title, mood, content, source) VALUES ('2026-12-17', '筆記', 'calm', ?, 'web')",
            (f"手寫日記裡提到{secret_topic}",),
        )
        await db.execute(
            "INSERT INTO user_profile_facts (category, fact_key, fact_value, source) VALUES ('work', 'project_secret', ?, 'user_explicit')",
            (f"負責{secret_topic}",),
        )
        await db.execute(
            "INSERT INTO user_profile_facts (category, fact_key, fact_value, source) VALUES ('hobby', 'drink', '黑咖啡', 'user_explicit')"
        )
        await db.execute(
            "INSERT INTO people_entities (name, aliases_json, relationship, summary, source) VALUES (?, '[]', '同事', '負責協調', 'auto_inferred')",
            (secret_kw,),
        )
        await db.execute(
            "INSERT INTO relationship_policies (policy_key, category, instruction, source, active) VALUES ('avoid_secret', 'boundary', ?, 'auto_inferred', 1)",
            (f"不要主動提起{secret_topic}",),
        )
        await db.execute(
            "INSERT INTO memory_embeddings (source_type, source_id, conversation_id, content_preview, model_name, dimensions, embedding_blob) VALUES ('message', 1, 1, ?, 'test-emb', 2, X'0000803F00000000')",
            (f"向量摘要：{secret_topic}",),
        )
        await db.execute(
            "INSERT INTO memory_briefs (brief_md, watermark_message_id, signals_processed) VALUES (?, 1, 0)",
            (f"近期都在忙{secret_topic}。",),
        )
        await db.commit()

        # Stage 1: read-only plan via Agent tool dispatcher
        stage1 = await dispatch_agent_tool(
            db, "plan_forget_memory", {"topic": secret_topic, "keywords": [secret_kw]}
        )
        plan = stage1.data
        assert plan["status"] == "pending"
        assert plan["counts"] == {
            "facts": 1,
            "people": 1,
            "policies": 1,
            "embeddings": 1,
            "briefs": 1,
            "uncleanable_messages": 1,
            "uncleanable_diaries": 1,
        }
        assert "不可逆" in plan["irreversible_notice"]
        assert "messages" in plan["cannot_clean_notice"]

        # Confirm Stage 1 deleted ZERO rows
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM user_profile_facts")).fetchone())["c"]) == 2  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM people_entities")).fetchone())["c"]) == 1  # type: ignore[index]

        # Stage 2 with confirmed=False MUST refuse and delete nothing
        refused = await dispatch_agent_tool(
            db,
            "execute_forget_plan",
            {"plan_token": plan["plan_token"], "user_explicitly_confirmed": False},
        )
        assert refused.data["status"] == "rejected"
        assert refused.data["cleaned_verified"] is False
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM user_profile_facts")).fetchone())["c"]) == 2  # type: ignore[index]

        # Stage 2 with confirmed=True executes full deletion & writes tombstone via Agent tool
        exec_step = await dispatch_agent_tool(
            db,
            "execute_forget_plan",
            {"plan_token": plan["plan_token"], "user_explicitly_confirmed": True},
        )
        executed = exec_step.data
        assert executed["status"] == "completed"
        assert executed["cleaned_verified"] is True
        assert executed["tombstone_written"] is True
        assert executed["deleted_counts"] == {
            "facts": 1,
            "people": 1,
            "policies": 1,
            "embeddings": 1,
            "briefs": 1,
        }

        # Unrelated fact survives; all targeted layers are empty; raw messages/diaries untouched
        rem_facts = await (await db.execute("SELECT fact_key FROM user_profile_facts")).fetchall()
        assert [str(r["fact_key"]) for r in rem_facts] == ["drink"]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM people_entities")).fetchone())["c"]) == 0  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies")).fetchone())["c"]) == 0  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM memory_embeddings")).fetchone())["c"]) == 0  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM memory_briefs")).fetchone())["c"]) == 0  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM messages")).fetchone())["c"]) == 1  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM diary_entries")).fetchone())["c"]) == 1  # type: ignore[index]

        # IRON PRIVACY CHECK: zero plaintext in forgotten_tombstones and forget_plans
        tomb_rows = await (await db.execute("SELECT * FROM forgotten_tombstones")).fetchall()
        plan_rows = await (await db.execute("SELECT * FROM forget_plans")).fetchall()
        raw_dump = json.dumps([dict(r) for r in tomb_rows] + [dict(r) for r in plan_rows], ensure_ascii=False)
        assert secret_topic not in raw_dump
        assert secret_kw not in raw_dump


@pytest.mark.asyncio
async def test_tombstone_blocks_dreamer_writeback(isolated_test_env: Path) -> None:
    """After forgetting a topic/person, L4 dreamer attempting to re-infer it MUST be silently blocked."""
    await init_db(isolated_test_env)
    forgotten_name = "前同事阿凱"

    async with get_db_connection(isolated_test_env) as db:
        await db.execute("INSERT INTO conversations (id, title, channel) VALUES (1, 'Daily', 'main')")
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', ?)",
            (f"今天偶遇{forgotten_name}聊了一下工作",),
        )
        await db.commit()

        plan = await plan_forget_memory(db, topic=forgotten_name)
        exec_res = await execute_forget_plan(db, plan["plan_token"], confirmed=True)
        assert exec_res["cleaned_verified"] is True
        assert await is_blocked_by_tombstones(db, [f"又聊到{forgotten_name}了"]) is True
        assert await is_blocked_by_tombstones(db, ["今天喝了一杯美式咖啡"]) is False

        # Mock Worker LLM tries to write back forgotten_name across facts, people, policies, brief + 1 safe fact
        dream_payload = json.dumps(
            {
                "facts": [
                    {"category": "social", "fact_key": "ex_colleague", "fact_value": f"偶遇{forgotten_name}", "fact_type": "fact"},
                    {"category": "preference", "fact_key": "coffee", "fact_value": "喜歡喝美式", "fact_type": "preference"},
                ],
                "people": [
                    {"name": forgotten_name, "aliases": ["阿凱"], "relationship": "前同事", "summary": "偶遇"},
                ],
                "policies": [
                    {"policy_key": "mention_akai", "category": "style", "instruction": f"可以聊聊{forgotten_name}"},
                ],
                "brief_md": f"使用者最近遇到{forgotten_name}。",
            },
            ensure_ascii=False,
        )
        mock_llm = _MockWorkerLLM(dream_payload)
        with patch("app.memory_consolidation.dreamer.get_llm_client_for_provider", AsyncMock(return_value=mock_llm)):
            run_res = await run_consolidation(db, force=True)

        assert run_res.status == "completed"
        assert run_res.facts_upserted == 1  # Only safe coffee fact written
        assert run_res.people_upserted == 0
        assert run_res.policies_upserted == 0
        assert run_res.brief_updated is False

        facts = await (await db.execute("SELECT fact_key FROM user_profile_facts")).fetchall()
        assert [str(r["fact_key"]) for r in facts] == ["coffee"]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM people_entities")).fetchone())["c"]) == 0  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies")).fetchone())["c"]) == 0  # type: ignore[index]


@pytest.mark.asyncio
async def test_expired_forget_plan_is_rejected(isolated_test_env: Path) -> None:
    """Executing a plan_token past its 10-minute TTL must fail and transition status to expired."""
    await init_db(isolated_test_env)
    t0 = datetime(2026, 12, 17, 5, 0, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT INTO user_profile_facts (category, fact_key, fact_value, source) VALUES ('misc', 'old_topic', '舊回憶內容', 'user_explicit')"
        )
        await db.commit()

        plan = await plan_forget_memory(db, topic="舊回憶", now_utc=t0)
        res = await execute_forget_plan(
            db, plan["plan_token"], confirmed=True, now_utc=t0 + timedelta(minutes=11)
        )
        assert res["status"] == "expired"
        assert res["cleaned_verified"] is False

        row = await (
            await db.execute("SELECT status FROM forget_plans WHERE plan_token = ?", (plan["plan_token"],))
        ).fetchone()
        assert row is not None and str(row["status"]) == "expired"
        # Fact was NOT deleted
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM user_profile_facts")).fetchone())["c"]) == 1  # type: ignore[index]


@pytest.mark.asyncio
async def test_people_policies_crud_user_explicit_protection_and_export(isolated_test_env: Path) -> None:
    """Verify REST CRUD sets user_explicit (immune to dreaming overwrite) and GET /export omits forgotten plaintext."""
    await init_db(isolated_test_env)
    client = TestClient(app)

    # 1. Create & edit Person via REST
    p_res = client.post(
        "/api/v1/memory/consolidation/people",
        json={"name": "林小美", "relationship": "妹妹", "summary": "在台北唸書"},
    )
    assert p_res.status_code == 201
    person = p_res.json()
    assert person["source"] == "user_explicit"

    p_upd = client.patch(
        f"/api/v1/memory/consolidation/people/{person['id']}",
        json={"summary": "剛畢業準備工作"},
    )
    assert p_upd.status_code == 200
    assert p_upd.json()["source"] == "user_explicit"
    assert p_upd.json()["summary"] == "剛畢業準備工作"

    # 2. Create & toggle Policy via REST
    pol_res = client.post(
        "/api/v1/memory/consolidation/policies",
        json={"policy_key": "late_night_tone", "category": "warmth", "instruction": "深夜對話放輕語氣"},
    )
    assert pol_res.status_code == 201
    pol = pol_res.json()
    assert pol["source"] == "user_explicit" and pol["active"] is True

    pol_upd = client.patch(
        f"/api/v1/memory/consolidation/policies/{pol['id']}",
        json={"instruction": "深夜簡短溫柔提醒早睡", "active": False},
    )
    assert pol_upd.status_code == 200
    assert pol_upd.json()["source"] == "user_explicit"
    assert pol_upd.json()["active"] is False

    # 3. Trigger dreamer trying to overwrite manual person & policy -> MUST be protected
    async with get_db_connection(isolated_test_env) as db:
        await db.execute("INSERT INTO conversations (id, title, channel) VALUES (1, 'Daily', 'main')")
        await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'user', '今天和林小美吃飯')")
        await db.commit()
        dream_json = json.dumps(
            {
                "facts": [],
                "people": [{"name": "林小美", "relationship": "同學", "summary": "錯誤猜測"}],
                "policies": [{"policy_key": "late_night_tone", "category": "banter", "instruction": "強制吐槽"}],
                "brief_md": "日常平穩。",
            },
            ensure_ascii=False,
        )
        with patch("app.memory_consolidation.dreamer.get_llm_client_for_provider", AsyncMock(return_value=_MockWorkerLLM(dream_json))):
            await run_consolidation(db, force=True)

    ppl_list = client.get("/api/v1/memory/consolidation/people").json()
    assert ppl_list[0]["summary"] == "剛畢業準備工作"
    pol_list = client.get("/api/v1/memory/consolidation/policies").json()
    assert pol_list[0]["instruction"] == "深夜簡短溫柔提醒早睡"

    # 4. Forget a sensitive topic via REST & verify GET /export omits it completely
    secret_str = "極機密黑歷史XYZ"
    client.post(
        "/api/v1/memory/consolidation/people",
        json={"name": secret_str, "relationship": "路人", "summary": "要忘掉的人"},
    )
    f_plan = client.post(
        "/api/v1/memory/consolidation/forget/plan",
        json={"topic": secret_str, "keywords": []},
    ).json()
    f_exec = client.post(
        "/api/v1/memory/consolidation/forget/execute",
        json={"plan_token": f_plan["plan_token"], "confirmed": True},
    ).json()
    assert f_exec["cleaned_verified"] is True

    tombs = client.get("/api/v1/memory/consolidation/tombstones").json()
    assert tombs["total"] == 1
    assert secret_str not in json.dumps(tombs, ensure_ascii=False)

    exp = client.get("/api/v1/memory/consolidation/export")
    assert exp.status_code == 200
    exp_data = exp.json()
    assert exp_data["filename"].startswith("wasat-memory-") and exp_data["filename"].endswith(".md")
    md = exp_data["markdown"]
    assert "## SOUL" in md and "## USER & MEMORY" in md and "## RECENT BRIEF" in md
    assert "## PEOPLE" in md and "## POLICIES" in md and "## FORGET PROTECTION" in md
    assert "林小美" in md
    assert "深夜簡短溫柔提醒早睡" in md
    assert "**1**" in md
    assert secret_str not in md

    # 5. Delete endpoints
    assert client.delete(f"/api/v1/memory/consolidation/people/{person['id']}").status_code == 200
    assert client.delete(f"/api/v1/memory/consolidation/policies/{pol['id']}").status_code == 200


def test_agent_has_zero_imports_from_memory_consolidation() -> None:
    """Architecture dependency matrix red line: backend/app/agent/ MUST NEVER import memory_consolidation."""
    agent_dir = Path(__file__).resolve().parent.parent / "app" / "agent"
    for py_file in sorted(agent_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert "memory_consolidation" not in alias.name, f"Forbidden import in {py_file.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert "memory_consolidation" not in mod, f"Forbidden from-import in {py_file.name}"
