"""Milestone 15I automated tests: Vision-todo matching, Lock 9 recall, multi-line recall, continuity, and open_loops TTL."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from app.agent.context_blocks import CORE_TOOL_SAFETY_GUARD_MD
from app.agent.continuity import build_previous_day_context_block
from app.agent.hybrid_search import build_auto_recall_block
from app.agent.recall_query import extract_recall_subqueries
from app.agent.schemas import AttachmentSummary
from app.agent.tool_selector import (
    collect_active_state_locks,
    resolve_turn_decision_outcome,
)
from app.agent.vector_memory import VectorSearchHit
from app.core.database import get_db_connection, init_db
from app.decision.schemas import TurnDecision
from app.memory_consolidation.store import apply_inferred_open_loops


def _make_att(att_id: int, extracted_text: str, category: str = "receipt_invoice") -> AttachmentSummary:
    return AttachmentSummary(
        id=att_id,
        conversation_id=1,
        message_id=1,
        kind="image",
        filename=f"att_{att_id}.jpg",
        mime_type="image/jpeg",
        size_bytes=1024,
        storage_path=f"2026-12/att_{att_id}.jpg",
        file_category=category,
        extracted_text=extracted_text,
        is_pinned=False,
        file_purged=False,
        created_at="2026-12-26 10:00:00",
    )


@pytest.mark.asyncio
async def test_1_vision_excerpt_matches_fifth_pending_todo_and_locks_schedule(isolated_test_env: Path) -> None:
    """Vision excerpt ('馬雅影印店 545 元 5 本平裝論文') matching pending todo #5 MUST lock schedule with 0ms LLM."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        conv_id = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('V6', 'web')")).lastrowid or 1)
        todos = [
            "整理桌面線材",
            "回覆社團信件",
            "預約牙醫洗牙",
            "採買牛奶與雞蛋",
            "馬雅影印店取論文並確認教授簽名",
            "繳交電信帳單",
        ]
        for idx, title in enumerate(todos, start=1):
            await db.execute(
                "INSERT INTO schedule_items (kind, title, status, start_at) VALUES ('todo', ?, 'pending', ?)",
                (title, f"2026-12-2{idx}T09:00:00"),
            )
        await db.commit()

        att = _make_att(10, "馬雅影印店 545 元 5 本平裝論文", category="receipt_invoice")
        locked, hints = await collect_active_state_locks(
            db, conv_id, [], [att], fast_path=False, user_message=""
        )
        assert "finance" in locked
        assert "schedule" in locked
        assert any(h.startswith("vision_matched_todos:") and "馬雅影印店" in h for h in hints)
        assert any(h.startswith("Pending todos:") and "馬雅影印店" in h for h in hints)


@pytest.mark.asyncio
async def test_2_implicit_completion_cues_and_composite_todo_guardrail(isolated_test_env: Path) -> None:
    """Everyday completion phrases lock schedule; composite partial-completion guardrail is present in prompt rules."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        conv_id = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('Comp', 'web')")).lastrowid or 1)
        await db.execute(
            "INSERT INTO schedule_items (kind, title, status) VALUES ('todo', '領取健檢報告並預約複診', 'pending')"
        )
        await db.commit()

        for msg in ("健檢報告出來了", "包裹剛剛領回了", "影印費付完了"):
            locked, hints = await collect_active_state_locks(
                db, conv_id, [], [], fast_path=False, user_message=msg
            )
            assert "schedule" in locked, f"Failed to lock schedule for: {msg}"
            assert "implicit_task_completion" in hints

    assert "複合待辦半完工護欄" in CORE_TOOL_SAFETY_GUARD_MD
    assert "update_schedule" in CORE_TOOL_SAFETY_GUARD_MD
    assert "嚴禁直接呼叫 `complete_schedule`" in CORE_TOOL_SAFETY_GUARD_MD


@pytest.mark.asyncio
async def test_3_lock9_recall_backref_coexists_with_lock8_and_respects_toggle(isolated_test_env: Path) -> None:
    """Lock 9 locks memory_search & flips Gate 1 needs_recall without breaking Lock 8 or bypassing user toggle."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        conv_id = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('L9', 'web')")).lastrowid or 1)
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('sticker_enabled', 'true', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('semantic_memory_enabled', 'true', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('semantic_auto_recall_enabled', 'false', 0)"
        )
        await db.commit()

        locked, hints = await collect_active_state_locks(
            db, conv_id, [], [], user_message="上次合庫沒對帳的，順便傳一張貓咪梗圖 GIF 給我"
        )
        assert "memory_search" in locked
        assert "attachment" in locked  # Lock 8 stays intact!
        assert "recall_backref" in hints
        assert "sticker_request" in hints

        gate1_no_recall = TurnDecision(
            tool_domains=[], needs_memory_recall=False, user_mood_energy="neutral", confidence=0.95
        )
        selected, needs_recall, _, _ = resolve_turn_decision_outcome(gate1_no_recall, hints)
        assert selected == set()
        assert needs_recall is True

        # Auto-recall toggle OFF MUST NOT be bypassed even when Lock 9 sets needs_recall=True
        mock_search = AsyncMock(return_value=[])
        with patch("app.agent.hybrid_search.search_vectors", mock_search):
            recalled = await build_auto_recall_block(db, "上次合庫沒對帳的記到哪了？", conv_id)
        assert recalled == ""
        assert mock_search.call_count == 0


@pytest.mark.asyncio
async def test_4_multiline_burst_subqueries_and_max_score_dedupe(isolated_test_env: Path) -> None:
    """Single-line keeps 1 vector call; multi-line burst splits <=3 subqueries and dedupes by max similarity."""
    assert extract_recall_subqueries("今天午餐吃了豚骨拉麵") == ["今天午餐吃了豚骨拉麵"]

    burst = "剛回到家好累喔\n順便去超商領了包裹\n對了上次合庫對帳記到哪了？\n等下還要去洗澡\n明天見"
    subqs = extract_recall_subqueries(burst, max_queries=3)
    assert len(subqs) == 3
    assert any("合庫對帳" in q for q in subqs[:-1])
    assert subqs[-1] == burst

    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        conv_id = int((await db.execute("INSERT INTO conversations (title, channel) VALUES ('Burst', 'discord')")).lastrowid or 1)
        await db.execute(
            """
            INSERT OR REPLACE INTO app_settings (key, value, is_secret)
            VALUES ('semantic_memory_enabled', 'true', 0),
                   ('semantic_auto_recall_enabled', 'true', 0),
                   ('semantic_auto_recall_top_k', '2', 0),
                   ('semantic_auto_recall_min_score', '0.50', 0)
            """
        )
        await db.commit()

        now_str = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        single_mock = AsyncMock(
            return_value=[VectorSearchHit("message", 91, 99, "合庫對帳已完成到十月", 0.88, now_str)]
        )
        with patch("app.agent.hybrid_search.search_vectors", single_mock):
            res_single = await build_auto_recall_block(db, "請問合庫對帳進度到哪裡了", conv_id)
        assert single_mock.call_count == 1
        assert "合庫對帳已完成到十月" in res_single

        async def _fake_multi_search(
            _db, query: str, **_kwargs
        ) -> list[VectorSearchHit]:
            if "合庫對帳" in query and "\n" not in query:
                return [VectorSearchHit("message", 91, 99, "合庫對帳差 320 元還沒核對", 0.92, now_str)]
            return [
                VectorSearchHit("message", 91, 99, "合庫對帳差 320 元還沒核對", 0.61, now_str),
                VectorSearchHit("message", 92, 99, "昨天去超商領蝦皮包裹", 0.78, now_str),
            ]

        multi_mock = AsyncMock(side_effect=_fake_multi_search)
        with patch("app.agent.hybrid_search.search_vectors", multi_mock):
            res_multi = await build_auto_recall_block(db, burst, conv_id)
        assert multi_mock.call_count == 3
        assert res_multi.count("合庫對帳差 320 元還沒核對") == 1
        assert "昨天去超商領蝦皮包裹" in res_multi


@pytest.mark.asyncio
async def test_5_continuity_three_tier_window(isolated_test_env: Path) -> None:
    """Continuity returns full block for 0..5 msgs, compact <=120-char memo for 6..15 msgs, and '' for >=16."""
    await init_db(isolated_test_env)
    now_utc = datetime(2026, 12, 26, 10, 0, 0, tzinfo=UTC)
    yest_str = (now_utc - timedelta(hours=12)).strftime("%Y-%m-%d %H:%M:%S")

    async with get_db_connection(isolated_test_env) as db:
        old_cid = int(
            (
                await db.execute(
                    "INSERT INTO conversations (title, channel, persona_id, is_archived, updated_at) "
                    "VALUES ('昨日', 'main', 1, 1, ?)",
                    (yest_str,),
                )
            ).lastrowid
            or 1
        )
        cur_cid = int(
            (
                await db.execute(
                    "INSERT INTO conversations (title, channel, persona_id, is_archived, updated_at) "
                    "VALUES ('今日', 'main', 1, 0, ?)",
                    (now_utc.strftime("%Y-%m-%d %H:%M:%S"),),
                )
            ).lastrowid
            or 2
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'user', ?, ?)",
            (old_cid, "昨晚合庫對帳還差 320 元沒有對完，打算明天早上再補查明細並補登到 Firefly。", yest_str),
        )
        await db.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, 'assistant', ?, ?)",
            (old_cid, "好喔，早點休息，明天我再陪你把合庫那筆 320 元對完！", yest_str),
        )
        await db.commit()

        full_0 = await build_previous_day_context_block(db, cur_cid, current_msg_count=0, now_utc=now_utc, persona_id=1)
        full_5 = await build_previous_day_context_block(db, cur_cid, current_msg_count=5, now_utc=now_utc, persona_id=1)
        compact_6 = await build_previous_day_context_block(db, cur_cid, current_msg_count=6, now_utc=now_utc, persona_id=1)
        compact_15 = await build_previous_day_context_block(db, cur_cid, current_msg_count=15, now_utc=now_utc, persona_id=1)
        empty_16 = await build_previous_day_context_block(db, cur_cid, current_msg_count=16, now_utc=now_utc, persona_id=1)

        assert "Previous Conversation Continuity" in full_0
        assert "Previous Conversation Continuity" in full_5
        assert "Previous Day Tail Memo" in compact_6
        assert "Previous Day Tail Memo" in compact_15
        body_line = compact_6.splitlines()[1].removeprefix("- ")
        assert len(body_line) <= 120
        assert "合庫" in body_line
        assert empty_16 == ""


@pytest.mark.asyncio
async def test_6_apply_inferred_open_loops_parses_and_clamps_expires_in_days(isolated_test_env: Path) -> None:
    """apply_inferred_open_loops honors expires_in_days (e.g. 3d) and clamps out-of-range values to 1..30."""
    await init_db(isolated_test_env)
    fixed_now = datetime(2026, 12, 26, 12, 0, 0, tzinfo=UTC)

    async with get_db_connection(isolated_test_env) as db:
        created_cnt, resolved_cnt = await apply_inferred_open_loops(
            db,
            [
                {"title": "合庫還沒對帳", "context_note": "差 320 元", "category": "life", "expires_in_days": 3},
                {"title": "極短效備忘", "context_note": "今天確認", "category": "life", "expires_in_days": 0},
                {"title": "超長效夾限測試", "context_note": "跨月準備", "category": "work_study", "expires_in_days": 99},
                {"title": "預設效期測試", "context_note": "面試進度", "category": "work_study"},
            ],
            [],
            now_utc=fixed_now,
        )
        assert created_cnt == 4 and resolved_cnt == 0

        rows = await (await db.execute("SELECT title, expires_at FROM open_loops")).fetchall()
        exp_map = {str(r["title"]): str(r["expires_at"]) for r in rows}

        def _iso_plus(days: int) -> str:
            return (fixed_now + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")

        assert exp_map["合庫還沒對帳"] == _iso_plus(3)
        assert exp_map["極短效備忘"] == _iso_plus(1)
        assert exp_map["超長效夾限測試"] == _iso_plus(30)
        assert exp_map["預設效期測試"] == _iso_plus(14)
