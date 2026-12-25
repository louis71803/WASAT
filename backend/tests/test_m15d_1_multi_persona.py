"""Milestone 15D-1 tests: multi-persona SQLite migration, Option-A threads, handoff, dual-track L4, L2 tags, global forget."""

import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import aiosqlite
import pytest
from app.agent.daily_rotation import (
    build_previous_day_context_block,
    get_active_daily_conversation,
    rotate_daily_conversation,
)
from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.hybrid_search import build_auto_recall_block, hybrid_search_memories
from app.agent.persona import (
    build_system_prompt,
    create_persona,
    delete_persona,
    update_persona,
)
from app.agent.schemas import PersonaCreateRequest, PersonaUpdateRequest
from app.agent.vector_memory import VectorSearchHit
from app.channels.discord.reactions import (
    handle_discord_raw_reaction_add,
    record_bot_message,
)
from app.core.database import get_db_connection, init_db
from app.finance.drafts import list_transaction_drafts
from app.llm.base import LLMResponse
from app.memory_consolidation.cleanup import run_safe_memory_cleanup
from app.memory_consolidation.crud import create_policy, list_policies
from app.memory_consolidation.dreamer import run_memory_consolidation
from app.memory_consolidation.exporter import export_memory_markdown
from app.memory_consolidation.overview import get_memory_overview
from app.memory_consolidation.policy_store import apply_inferred_policies
from app.memory_consolidation.schemas import (
    ConsolidationCleanupRequest,
    PolicyCreateRequest,
)


class _DualTrackSpyLLM:
    """Scripted Worker LLM capturing prompts for Layer A and per-persona Layer B calls."""

    def __init__(self) -> None:
        self.calls: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: Any = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.calls.append(messages)
        sys_text = str(messages[0]["content"])
        user_text = str(messages[1]["content"])
        if "Layer-A objective" in sys_text:
            return LLMResponse(
                content=json.dumps(
                    {
                        "facts": [
                            {"category": "hobby", "fact_key": "favorite_noodle", "fact_value": "喜歡吃豚骨拉麵", "confidence": 0.9}
                        ],
                        "people": [],
                        "brief_md": "使用者近期品嚐了拉麵並整理專案進度。",
                    },
                    ensure_ascii=False,
                )
            )
        if "Target Persona: 惠惠" in user_text:
            return LLMResponse(
                content=json.dumps(
                    {
                        "policies": [
                            {"policy_key": "shared_key", "category": "banter", "instruction": "對惠惠可以偶爾接中二梗", "confidence": 0.85}
                        ]
                    },
                    ensure_ascii=False,
                )
            )
        return LLMResponse(
            content=json.dumps(
                {
                    "policies": [
                        {"policy_key": "shared_key", "category": "warmth", "instruction": "對溫柔學姊維持舒緩安撫節奏", "confidence": 0.88}
                    ]
                },
                ensure_ascii=False,
            )
        )


@pytest.mark.asyncio
async def test_1_lossless_sqlite_migration_and_composite_unique(isolated_test_env: Path) -> None:
    """Legacy DB without persona_id migrates losslessly, preserves IDs, and allows duplicate policy_key across personas."""
    async with aiosqlite.connect(isolated_test_env) as raw_db:
        await raw_db.executescript(
            """
            CREATE TABLE personas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                content_md TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'web',
                is_archived INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE relationship_policies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                policy_key TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL DEFAULT 'style',
                instruction TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'auto_inferred',
                confidence REAL NOT NULL DEFAULT 0.7,
                active INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE interaction_signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                signal_type TEXT NOT NULL,
                message_id INTEGER NULL,
                discord_message_id TEXT NULL,
                signal_value TEXT NOT NULL,
                context_snippet TEXT NOT NULL DEFAULT '',
                processed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            INSERT INTO personas (id, name, content_md, is_active) VALUES (1, '舊管家', '# Butler', 0);
            INSERT INTO personas (id, name, content_md, is_active) VALUES (2, '惠惠', '# Megumin', 1);
            INSERT INTO conversations (id, title, channel, is_archived) VALUES (5, '2026-12-25 對話', 'main', 0);
            INSERT INTO conversations (id, title, channel, is_archived) VALUES (6, '2026-12-20 對話', 'main', 1);
            INSERT INTO relationship_policies (id, policy_key, category, instruction, source)
            VALUES (10, 'late_night_tone', 'warmth', '深夜溫柔提醒早睡', 'user_explicit');
            INSERT INTO relationship_policies (id, policy_key, category, instruction, source)
            VALUES (20, 'concise_reply', 'style', '精簡回覆', 'auto_inferred');
            INSERT INTO interaction_signals (signal_type, discord_message_id, signal_value, processed)
            VALUES ('discord_reaction', '555', '👍', 0);
            """
        )
        await raw_db.commit()

    await init_db(isolated_test_env)
    await init_db(isolated_test_env)  # verify idempotent second run

    async with get_db_connection(isolated_test_env) as db:
        pols = await (await db.execute("SELECT id, persona_id, policy_key, source FROM relationship_policies ORDER BY id")).fetchall()
        assert [(int(r["id"]), int(r["persona_id"]), str(r["policy_key"]), str(r["source"])) for r in pols] == [
            (10, 2, "late_night_tone", "user_explicit"),
            (20, 2, "concise_reply", "auto_inferred"),
        ]
        # Persona 1 can now create the exact same policy_key without conflict
        p1_pol = await create_policy(
            db, PolicyCreateRequest(policy_key="late_night_tone", category="style", instruction="管家版晚安規則", persona_id=1)
        )
        assert p1_pol.persona_id == 1 and p1_pol.policy_key == "late_night_tone"

        # Active unarchived main conv & pending signal backfilled to active persona (2); archived conv stays NULL
        c5 = await (await db.execute("SELECT persona_id FROM conversations WHERE id = 5")).fetchone()
        c6 = await (await db.execute("SELECT persona_id FROM conversations WHERE id = 6")).fetchone()
        sig = await (await db.execute("SELECT persona_id FROM interaction_signals")).fetchone()
        assert int(c5["persona_id"]) == 2  # type: ignore[index]
        assert c6["persona_id"] is None  # type: ignore[index]
        assert int(sig["persona_id"]) == 2  # type: ignore[index]


@pytest.mark.asyncio
async def test_2_option_a_daily_isolation_handoff_and_old_thread_lock(isolated_test_env: Path) -> None:
    """Option A preserves A's thread & pending draft on switch, injects anti-mimicry handoff to B, locks old thread persona."""
    await init_db(isolated_test_env)
    now_utc = datetime(2026, 12, 25, 13, 10, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        pa = await create_persona(
            db,
            PersonaCreateRequest(
                name="惠惠",
                content_md="# Identity\n吾輩乃紅魔族第一魔法師惠惠！",
                is_active=True,
                avatar_pack_id="custom/megumin.iki",
            ),
        )
        assert pa.avatar_pack_id == "custom/megumin.iki"
        pb = await create_persona(
            db,
            PersonaCreateRequest(
                name="溫柔學姊",
                content_md="# Identity\n你是溫柔細心的學姊，說話輕聲細語。",
                is_active=False,
            ),
        )
        await create_policy(db, PolicyCreateRequest(policy_key="p_rule", category="banter", instruction="惠惠專屬吐槽策略", persona_id=pa.id))
        await create_policy(db, PolicyCreateRequest(policy_key="p_rule", category="warmth", instruction="學姊專屬溫柔策略", persona_id=pb.id))

        # Chat in A's daily thread and leave a pending transaction draft
        a_conv = await get_active_daily_conversation(db, create_if_missing=True, now_utc=now_utc)
        assert a_conv is not None and a_conv.persona_id == pa.id and "惠惠" in a_conv.title
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'user', '剛買了260元豚骨拉麵', '2026-12-25 13:05:00')",
            (a_conv.id,),
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'assistant', '吾輩已幫你開好拉麵草稿囉！', '2026-12-25 13:05:10')",
            (a_conv.id,),
        )
        await db.execute(
            """
            INSERT INTO transaction_drafts (conversation_id, title, amount, currency, tx_type, tx_date, status)
            VALUES (?, '豚骨拉麵', 260, 'TWD', 'withdrawal', '2026-12-25', 'pending')
            """,
            (a_conv.id,),
        )
        await db.commit()

        # Switch active persona to B
        await update_persona(db, pb.id, PersonaUpdateRequest(is_active=True))
        b_conv = await get_active_daily_conversation(db, create_if_missing=True, now_utc=now_utc)
        assert b_conv is not None and b_conv.id != a_conv.id and b_conv.persona_id == pb.id and "溫柔學姊" in b_conv.title

        # Verify A's thread stays unarchived & pending draft is 100% intact
        a_row = await (await db.execute("SELECT is_archived FROM conversations WHERE id = ?", (a_conv.id,))).fetchone()
        assert a_row is not None and int(a_row["is_archived"]) == 0
        drafts = await list_transaction_drafts(db, status_filter="pending", conversation_id=a_conv.id)
        assert len(drafts) == 1 and drafts[0].title == "豚骨拉麵"

        # Verify B receives cross-persona handoff context with anti-mimicry guardrail
        handoff = await build_previous_day_context_block(db, b_conv.id, current_msg_count=0, now_utc=now_utc)
        assert "Companion Handoff Context" in handoff
        assert "惠惠" in handoff
        assert "NEVER mimic 惠惠's catchphrases" in handoff
        assert "260元豚骨拉麵" in handoff

        # Old thread anti-bleed lock: while global active is B, passing A's conversation_id loads A's SOUL & A's policy
        locked_prompt = await build_system_prompt(db, conversation_id=a_conv.id)
        assert "紅魔族第一魔法師惠惠" in locked_prompt
        assert "惠惠專屬吐槽策略" in locked_prompt
        assert "學姊專屬溫柔策略" not in locked_prompt

        # Rotating B's daily thread does NOT archive A's today thread
        rotated_b = await rotate_daily_conversation(db, now_utc=now_utc)
        assert rotated_b.persona_id == pb.id and rotated_b.id != b_conv.id
        a_row_after = await (await db.execute("SELECT is_archived FROM conversations WHERE id = ?", (a_conv.id,))).fetchone()
        assert a_row_after is not None and int(a_row_after["is_archived"]) == 0

        # Switching back to A seamlessly resumes A's original thread
        await update_persona(db, pa.id, PersonaUpdateRequest(is_active=True))
        resumed_a = await get_active_daily_conversation(db, create_if_missing=False, now_utc=now_utc)
        assert resumed_a is not None and resumed_a.id == a_conv.id


@pytest.mark.asyncio
async def test_3_dual_track_dreaming_policy_caps_and_cleanup_isolation(isolated_test_env: Path) -> None:
    """Dual-track dreaming isolates Layer A (no SOUL) & Layer B per persona, and caps/GC never evict sibling personas."""
    await init_db(isolated_test_env)
    now_utc = datetime(2026, 12, 25, 19, 30, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('discord_allowed_user_id', '1001', 0)"
        )
        pa = await create_persona(db, PersonaCreateRequest(name="惠惠", content_md="SOUL_UNIQUE_MEGUMIN_EXPLOSION", is_active=True))
        pb = await create_persona(db, PersonaCreateRequest(name="溫柔學姊", content_md="SOUL_UNIQUE_SENPAI_WARMTH", is_active=False))
        ca = await get_active_daily_conversation(db, create_if_missing=True, now_utc=now_utc, persona_id=pa.id)
        cb = await get_active_daily_conversation(db, create_if_missing=True, now_utc=now_utc, persona_id=pb.id)
        assert ca is not None and cb is not None

        m_a1 = int((await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '我最愛豚骨拉麵')", (ca.id,))).lastrowid or 1)
        m_a2 = int((await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', '吾輩也愛！')", (ca.id,))).lastrowid or 2)
        m_b1 = int((await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', '今天加班好累')", (cb.id,))).lastrowid or 3)
        m_b2 = int((await db.execute("INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', '辛苦了，先喝杯熱茶休息吧')", (cb.id,))).lastrowid or 4)
        await db.commit()
        assert m_a1 and m_b1

        # Record Discord reactions for A and B via 3-tuple cache
        record_bot_message("7001", m_a2, "吾輩也愛！", persona_id=pa.id)
        record_bot_message("7002", m_b2, "辛苦了，先喝杯熱茶休息吧", persona_id=pb.id)
        fake_client = SimpleNamespace(user=SimpleNamespace(id=9999))
        assert await handle_discord_raw_reaction_add(fake_client, SimpleNamespace(user_id=1001, message_id=7001, emoji="😂")) is True
        assert await handle_discord_raw_reaction_add(fake_client, SimpleNamespace(user_id=1001, message_id=7002, emoji="❤️")) is True

        spy = _DualTrackSpyLLM()
        with patch("app.memory_consolidation.dreamer.get_llm_client_for_provider", AsyncMock(return_value=spy)):
            res = await run_memory_consolidation(db, force=True, now_utc=now_utc)

        assert res.status == "completed"
        assert res.facts_upserted == 1
        assert res.brief_updated is True
        assert res.policies_upserted == 2
        assert res.signals_processed == 2
        # 1 Layer-A call + 2 Layer-B calls (one for A, one for B)
        assert len(spy.calls) == 3
        track_a_prompt = str(spy.calls[0][1]["content"])
        assert "SOUL_UNIQUE_MEGUMIN_EXPLOSION" not in track_a_prompt
        assert "SOUL_UNIQUE_SENPAI_WARMTH" not in track_a_prompt
        assert "assistant(惠惠)" in track_a_prompt and "assistant(溫柔學姊)" in track_a_prompt

        pols_a = await list_policies(db, persona_id=pa.id)
        pols_b = await list_policies(db, persona_id=pb.id)
        assert len(pols_a) == 1 and "惠惠" in pols_a[0].instruction
        assert len(pols_b) == 1 and "溫柔學姊" in pols_b[0].instruction

        # Overview & Export respect per-persona separation
        ov_b = await get_memory_overview(db, persona_id=pb.id)
        assert ov_b.persona_id == pb.id and ov_b.persona_name == "溫柔學姊"
        assert len(ov_b.policies) == 1 and "溫柔學姊" in ov_b.policies[0].instruction
        exp = await export_memory_markdown(db)
        assert "### 惠惠" in exp.markdown and "### 溫柔學姊" in exp.markdown

        # Seed extra active & paused auto policies for A, then flood B with 15 policies (8-cap & 5-paused GC)
        for i in range(3):
            await db.execute(
                "INSERT INTO relationship_policies (persona_id, policy_key, category, instruction, source, active) "
                "VALUES (?, ?, 'style', ?, 'auto_inferred', 1)",
                (pa.id, f"a_active_{i}", f"A活躍{i}"),
            )
            await db.execute(
                "INSERT INTO relationship_policies (persona_id, policy_key, category, instruction, source, active) "
                "VALUES (?, ?, 'style', ?, 'auto_inferred', 0)",
                (pa.id, f"a_paused_{i}", f"A停用{i}"),
            )
        await db.commit()

        flood_b = [
            {"policy_key": f"b_gen_{i}", "category": "style", "instruction": f"B策略{i}", "confidence": 0.5 + i * 0.02}
            for i in range(15)
        ]
        await apply_inferred_policies(db, flood_b, persona_id=pb.id, max_active=8, max_paused_auto=5)

        a_active = int((await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies WHERE persona_id = ? AND active = 1", (pa.id,))).fetchone())["c"])  # type: ignore[index]
        a_paused = int((await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies WHERE persona_id = ? AND active = 0", (pa.id,))).fetchone())["c"])  # type: ignore[index]
        b_active = int((await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies WHERE persona_id = ? AND active = 1", (pb.id,))).fetchone())["c"])  # type: ignore[index]
        b_paused = int((await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies WHERE persona_id = ? AND active = 0", (pb.id,))).fetchone())["c"])  # type: ignore[index]
        assert a_active == 4 and a_paused == 3  # A 100% untouched!
        assert b_active == 8 and b_paused <= 5

        # Cleanup scoped to B must NOT delete A's paused auto policies
        clean_b = await run_safe_memory_cleanup(
            db, ConsolidationCleanupRequest(remove_paused_auto_policies=True, semantic_dedupe_with_llm=False, persona_id=pb.id)
        )
        assert clean_b.paused_policies_deleted == b_paused
        a_paused_after = int((await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies WHERE persona_id = ? AND active = 0", (pa.id,))).fetchone())["c"])  # type: ignore[index]
        assert a_paused_after == 3


@pytest.mark.asyncio
async def test_4_l2_persona_tags_global_forget_and_persona_delete_cleanup(isolated_test_env: Path) -> None:
    """L2 search & auto-recall tag persona_name, safe forget cleans globally across personas, delete_persona cleans safely."""
    await init_db(isolated_test_env)

    async with get_db_connection(isolated_test_env) as db:
        pa = await create_persona(db, PersonaCreateRequest(name="惠惠", content_md="# Megumin", is_active=True))
        pb = await create_persona(db, PersonaCreateRequest(name="溫柔學姊", content_md="# Senpai", is_active=True))
        ca = await get_active_daily_conversation(db, create_if_missing=True, persona_id=pa.id)
        cb = await get_active_daily_conversation(db, create_if_missing=True, persona_id=pb.id)
        assert ca is not None and cb is not None

        mid_a = int(
            (
                await db.execute(
                    "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', '推薦台北東區那間隱藏版拉麵店！')",
                    (ca.id,),
                )
            ).lastrowid
            or 1
        )
        await db.execute(
            "INSERT INTO relationship_policies (persona_id, policy_key, category, instruction, active) "
            "VALUES (?, 'secret_a', 'boundary', '不要提起赤壁機密專案', 1)",
            (pa.id,),
        )
        await db.execute(
            "INSERT INTO relationship_policies (persona_id, policy_key, category, instruction, active) "
            "VALUES (?, 'secret_b', 'boundary', '赤壁機密專案絕對保密', 1)",
            (pb.id,),
        )
        await db.execute(
            "INSERT INTO relationship_policies (persona_id, policy_key, category, instruction, active) "
            "VALUES (?, 'keep_b', 'warmth', '學姊溫柔打招呼', 1)",
            (pb.id,),
        )
        await db.execute(
            "INSERT INTO interaction_signals (signal_type, persona_id, signal_value) VALUES ('discord_reaction', ?, '👍')",
            (pb.id,),
        )
        await db.commit()

        # L2 keyword search by persona name ("惠惠") finds A's message and attaches persona_name
        hits = await hybrid_search_memories(db, "惠惠", limit=5)
        assert len(hits) == 1 and hits[0].persona_name == "惠惠"

        # Auto-recall annotates "與 惠惠 的對話"
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('semantic_memory_enabled', 'true', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('semantic_auto_recall_enabled', 'true', 0)"
        )
        await db.commit()
        fake_vec_hits = [
            VectorSearchHit("message", mid_a, ca.id, "推薦台北東區那間隱藏版拉麵店！", 0.91, "2026-12-25 12:00:00")
        ]
        with patch("app.agent.hybrid_search.search_vectors", AsyncMock(return_value=fake_vec_hits)):
            recall_md = await build_auto_recall_block(db, "上次惠惠推薦哪間拉麵店呢？", cb.id)
        assert "Chat · 與 惠惠 的對話" in recall_md
        assert "never mimic their catchphrases" in recall_md

        # Global safe forget wipes matching policies across BOTH Persona A and Persona B
        plan = await plan_forget_memory(db, topic="赤壁機密")
        assert plan["counts"]["policies"] == 2
        exec_res = await execute_forget_plan(db, plan["plan_token"], confirmed=True)
        assert exec_res["cleaned_verified"] is True and exec_res["deleted_counts"]["policies"] == 2
        rem_secret = int(
            (await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies WHERE instruction LIKE '%赤壁機密%'")).fetchone())["c"]  # type: ignore[index]
        )
        assert rem_secret == 0

        # Deleting active Persona B cleans B's policies, preserves B's conversation (archived), nulls signal persona_id, promotes fallback
        assert await delete_persona(db, pb.id) is True
        b_pols = int((await (await db.execute("SELECT COUNT(*) AS c FROM relationship_policies WHERE persona_id = ?", (pb.id,))).fetchone())["c"])  # type: ignore[index]
        assert b_pols == 0
        cb_row = await (await db.execute("SELECT is_archived, persona_id FROM conversations WHERE id = ?", (cb.id,))).fetchone()
        assert cb_row is not None and int(cb_row["is_archived"]) == 1 and cb_row["persona_id"] is None
        sig_row = await (await db.execute("SELECT persona_id FROM interaction_signals")).fetchone()
        assert sig_row is not None and sig_row["persona_id"] is None
        active_row = await (await db.execute("SELECT id FROM personas WHERE is_active = 1")).fetchone()
        assert active_row is not None and int(active_row["id"]) != pb.id
