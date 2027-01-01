"""Milestone 15H-3.2 automated regression tests: 12-Q dynamic phrasing, lossless Q30->A12 migration, G1-5 reflection & goal review prompts, weekly proactive goals, structured synthesis actions, and Goal Coach."""

from __future__ import annotations

import ast
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from app.core.database import get_db_connection, init_db
from app.core.migrations_reviews import (
    _LEGACY_Q30_TO_A12,
    migrate_annual_answers_q30_to_a12,
)
from app.llm.base import LLMResponse
from app.llm.factory import set_llm_client_override
from app.main import app
from app.proactive.prompt_builder import assemble_companion_prompt
from app.proactive.schemas import ProactiveRuleResponse
from app.reports.annual_questions import (
    LEGACY_Q30_TO_A12,
    format_year_ref,
    get_annual_questions_catalog,
)
from fastapi.testclient import TestClient

WASAT_ROOT = Path(__file__).resolve().parents[2]


class _CapturingWorkerLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.captured_messages: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: Any = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.captured_messages.append(messages)
        return LLMResponse(content=self.reply, model="mock-worker")


def test_1_12_question_catalog_dynamic_year_phrasing_and_mapping_parity() -> None:
    """Verify 12-question catalog, starter 4 IDs, natural dynamic year phrasing, and Q30->A12 parity."""
    assert LEGACY_Q30_TO_A12 == _LEGACY_Q30_TO_A12
    assert len(LEGACY_Q30_TO_A12) == 30
    assert format_year_ref(2026, current_year=2027) == "去年（2026）"
    assert format_year_ref(2027, current_year=2027) == "今年（2027）"
    assert format_year_ref(2024, current_year=2027) == "2024 年"

    cat_prev = get_annual_questions_catalog(review_year=2026, current_year=2027)
    assert cat_prev["total_questions"] == 12
    assert cat_prev["starter_question_ids"] == ["A01", "A03", "A07", "A11"]
    a01_prev = cat_prev["groups"][0]["questions"][0]["title"]
    assert a01_prev.startswith("去年（2026）")
    assert "{year_ref}" not in a01_prev

    cat_cur = get_annual_questions_catalog(review_year=2027, current_year=2027)
    a01_cur = cat_cur["groups"][0]["questions"][0]["title"]
    assert a01_cur.startswith("今年（2027）")


@pytest.mark.asyncio
async def test_2_lossless_q30_to_a12_migration_and_idempotency(isolated_test_env: Path) -> None:
    """Seed legacy Q01/Q03/Q05/Q06/Q07/Q11 -> migrate once -> 0 chars lost, exact A* slots, 100% idempotent."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute("DELETE FROM app_settings WHERE key = 'migration_annual_q30_to_a12_v1'")
        cur = await db.execute(
            "INSERT INTO annual_reviews (review_year, start_date, end_date) VALUES (2026, '2026-01-01', '2026-12-31')"
        )
        rid = int(cur.lastrowid or 1)
        legacy_seed = [
            ("Q01", "今年關鍵字：紮實前行"),
            ("Q03", "秋天意外接到跨領域合作"),
            ("Q05", "每天睡前寫三行日記的平凡小事"),
            ("Q06", "游泳與深度寫作讓我能量滿滿"),
            ("Q07", "深夜無意識滑短影音最耗電"),
            ("Q11", "和阿明在咖啡廳那場深聊特別安心"),
        ]
        for qid, text in legacy_seed:
            await db.execute(
                "INSERT INTO annual_review_answers (review_id, question_id, answer_md) VALUES (?, ?, ?)",
                (rid, qid, text),
            )
        await db.commit()

        migrated = await migrate_annual_answers_q30_to_a12(db)
        await db.commit()
        assert migrated == 6

        rows = await (
            await db.execute(
                "SELECT question_id, answer_md FROM annual_review_answers WHERE review_id = ? ORDER BY question_id ASC",
                (rid,),
            )
        ).fetchall()
        ans_map = {str(r["question_id"]): str(r["answer_md"]) for r in rows}
        assert set(ans_map.keys()) == {"A01", "A02", "A03", "A05"}
        assert "【原 Q01】今年關鍵字：紮實前行" in ans_map["A01"]
        assert "【原 Q03】秋天意外接到跨領域合作" in ans_map["A01"]
        assert ans_map["A02"] == "每天睡前寫三行日記的平凡小事"
        assert "【原 Q06】游泳與深度寫作讓我能量滿滿" in ans_map["A03"]
        assert "【原 Q07】深夜無意識滑短影音最耗電" in ans_map["A03"]
        assert ans_map["A05"] == "和阿明在咖啡廳那場深聊特別安心"

        # Second run MUST be a no-op (100% idempotent)
        migrated_again = await migrate_annual_answers_q30_to_a12(db)
        assert migrated_again == 0
        rows_after = await (
            await db.execute(
                "SELECT question_id, answer_md FROM annual_review_answers WHERE review_id = ? ORDER BY question_id ASC",
                (rid,),
            )
        ).fetchall()
        assert {str(r["question_id"]): str(r["answer_md"]) for r in rows_after} == ans_map


@pytest.mark.asyncio
async def test_3_annual_generate_injects_g1_to_g5_reflections_and_goal_review_prompts(
    isolated_test_env: Path,
) -> None:
    """Verify G1-5 reflections & goals enter LLM prompt when present, 0-answer works, and placeholders are resolved."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('user_name', '阿凱', 0)"
        )
        await db.commit()

    ai_json = json.dumps(
        {
            "quarterly_highlights": {"Q1": "起步", "Q2": "", "Q3": "", "Q4": "收尾"},
            "dimensions": {
                "work_study": "{{USER_NAME}}在專注上很穩",
                "health_energy": "規律運動有感",
                "relationships": "安心連結",
                "self_investment": "資源分配清楚",
            },
            "goals_review": "今年完成了核心目標",
            "recurring_patterns": ["重視睡眠"],
            "suggested_next_goals": ["每週散步三次"],
            "companion_letter": "## 寫給 {{USER_NAME}}\n我是 {{BOT_NAME}}，看到你一步步完成目標真替你開心！",
        },
        ensure_ascii=False,
    )

    # First: 0 answers -> no User Self-Reflections block
    llm_empty = _CapturingWorkerLLM(ai_json)
    set_llm_client_override(llm_empty)
    with TestClient(app) as client:
        r0 = client.post("/api/v1/reports/annual/2026/generate", json={"bypass_cache": True})
        assert r0.status_code == 200
        assert "## User Self-Reflections (Groups 1–5)" not in llm_empty.captured_messages[0][1]["content"]
        assert "{{USER_NAME}}" not in r0.json()["companion_letter"]
        assert "{{BOT_NAME}}" not in r0.json()["companion_letter"]
        assert "阿凱" in r0.json()["companion_letter"]
        assert "{{USER_NAME}}" not in r0.json()["ai_summary"]["dimensions"]["work_study"]

        # Seed 2026 goal, 2027 goal, and A01/A03/A12 answers (A12 is Group 6 -> excluded from G1-5!)
        client.post(
            "/api/v1/reports/goals",
            json={"target_year": 2026, "title": "跑完半程馬拉松", "status": "completed"},
        )
        client.post(
            "/api/v1/reports/goals",
            json={"target_year": 2027, "title": "深耕系統架構設計", "status": "active"},
        )
        client.put(
            "/api/v1/reports/annual/2026/answers",
            json={
                "answers": [
                    {"question_id": "A01", "answer_md": "十月獨旅京都徹底充電"},
                    {"question_id": "A03", "answer_md": "早起游泳讓我一整天都很穩"},
                    {"question_id": "A12", "answer_md": "下個月實驗每晚十一點關螢幕"},
                ]
            },
        )

        llm_with = _CapturingWorkerLLM(ai_json)
        set_llm_client_override(llm_with)
        r1 = client.post("/api/v1/reports/annual/2026/generate", json={"bypass_cache": True})
        assert r1.status_code == 200
        sys_msg = llm_with.captured_messages[0][0]["content"]
        usr_msg = llm_with.captured_messages[0][1]["content"]
        assert "## User Self-Reflections (Groups 1–5)" in usr_msg
        assert "十月獨旅京都徹底充電" in usr_msg
        assert "早起游泳讓我一整天都很穩" in usr_msg
        assert "下個月實驗每晚十一點關螢幕" not in usr_msg  # Group 6 stays out of G1-5
        assert "跑完半程馬拉松" in usr_msg
        assert "深耕系統架構設計" in usr_msg
        assert "嚴禁使用 `####`" in sys_msg


@pytest.mark.asyncio
async def test_4_synthesize_action_suggestions_and_goal_coach_no_placeholders(
    isolated_test_env: Path,
) -> None:
    """Verify structured synthesize action_suggestions & POST /goals/coach with zero residual placeholders."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('user_name', '小宇', 0)"
        )
        await db.commit()

    synth_json = json.dumps(
        {
            "synthesis_md": "## 核心線索\n{{USER_NAME}}在規律運動與深度交流中最有能量，{{BOT_NAME}}會陪你慢慢調。",
            "action_suggestions": [
                {
                    "title": "每週三晚間固定游泳 40 分鐘",
                    "goal_type": "keep_practice",
                    "category": "health",
                    "why_note": "給 {{USER_NAME}} 最穩定的充電時段，不求速度只求下水。",
                }
            ],
        },
        ensure_ascii=False,
    )
    coach_json = json.dumps(
        {
            "coach_comment": "{{USER_NAME}}想「交到女朋友」是很棒的期待！{{BOT_NAME}}陪你先拆成自己可控的小互動。",
            "refined_title": "拓展真實生活圈並建立穩定互動連結",
            "refined_why_note": "讓 {{USER_NAME}} 在自然舒服的興趣場合認識合拍對象。",
            "suggested_steps": [
                {
                    "title": "每週主動參加 1 場線下興趣／運動交流活動",
                    "goal_type": "monthly_experiment",
                    "category": "relationships",
                    "why_note": "先把重點放在拓展真實互動圈，而非強求立刻有結果。",
                    "suggested_check_in_days": 30,
                },
                {
                    "title": "每月主動約 2 位好久不見的朋友吃飯聊天",
                    "goal_type": "keep_practice",
                    "category": "relationships",
                    "why_note": "練習輕鬆自在的雙向對話，同時保持好心情。",
                    "suggested_check_in_days": 30,
                },
            ],
        },
        ensure_ascii=False,
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/reports/annual/2026/answers",
            json={"answers": [{"question_id": "A03", "answer_md": "游泳很療癒"}]},
        )

        set_llm_client_override(_CapturingWorkerLLM(synth_json))
        syn = client.post("/api/v1/reports/annual/2026/synthesize", json={})
        assert syn.status_code == 200
        body = syn.json()
        assert "{{USER_NAME}}" not in body["reflection_synthesis_md"]
        assert "{{BOT_NAME}}" not in body["reflection_synthesis_md"]
        assert "小宇" in body["reflection_synthesis_md"]
        assert len(body["action_suggestions"]) == 1
        assert body["action_suggestions"][0]["title"] == "每週三晚間固定游泳 40 分鐘"
        assert "{{USER_NAME}}" not in body["action_suggestions"][0]["why_note"]

        # Persists cleanly on subsequent GET
        fetched = client.get("/api/v1/reports/annual/2026")
        assert fetched.status_code == 200
        assert len(fetched.json()["action_suggestions"]) == 1

        # Goal Coach endpoint
        set_llm_client_override(_CapturingWorkerLLM(coach_json))
        coach = client.post(
            "/api/v1/reports/goals/coach",
            json={
                "target_year": 2027,
                "title": "交到女朋友",
                "category": "人際與關係",
                "goal_type": "annual_goal",
                "why_note": "想找個能一起分享日常的人",
            },
        )
        assert coach.status_code == 200
        c_body = coach.json()
        assert "小宇" in c_body["coach_comment"]
        assert "{{USER_NAME}}" not in c_body["coach_comment"]
        assert "{{BOT_NAME}}" not in c_body["coach_comment"]
        assert "{{USER_NAME}}" not in c_body["refined_why_note"]
        assert c_body["refined_title"] == "拓展真實生活圈並建立穩定互動連結"
        assert len(c_body["suggested_steps"]) == 2
        assert c_body["suggested_steps"][0]["suggested_check_in_days"] == 30


@pytest.mark.asyncio
async def test_5_weekly_proactive_review_injects_active_goals_only(isolated_test_env: Path) -> None:
    """Weekly proactive review attaches up to 3 active annual goals; normal rules do not."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        for title, st in (
            ("每週重訓三次", "active"),
            ("讀完六本好書", "active"),
            ("已放下舊目標", "dropped"),
        ):
            await db.execute(
                "INSERT INTO review_goals (target_year, title, status) VALUES (2027, ?, ?)",
                (title, st),
            )
        await db.commit()

        now_local = datetime(2027, 1, 3, 20, 0)
        weekly_rule = ProactiveRuleResponse(
            id=1, name="每週回顧", rule_type="weekly_review", trigger_type="weekly",
            day_of_week="sun", time_of_day="20:00", prompt_hint="",
            enabled=True, desk_only=False, last_triggered_at=None,
            created_at="2027-01-01", updated_at="2027-01-01",
        )
        msgs_w = await assemble_companion_prompt(db, weekly_rule, now_local, "Asia/Taipei")
        user_w = msgs_w[1]["content"]
        assert "每週重訓三次" in user_w
        assert "讀完六本好書" in user_w
        assert "已放下舊目標" not in user_w

        daily_rule = weekly_rule.model_copy(update={"rule_type": "checkin", "name": "日常問候"})
        msgs_d = await assemble_companion_prompt(db, daily_rule, now_local, "Asia/Taipei")
        assert "每週重訓三次" not in msgs_d[1]["content"]


def test_6_ast_boundaries_for_proactive_core_and_reports() -> None:
    """Ensure proactive/ does not import reports/, migrations_reviews.py stays core-only, and reports/ has no memory_consolidation."""
    app_dir = WASAT_ROOT / "backend" / "app"

    def _imports(paths: list[Path]) -> set[str]:
        found: set[str] = set()
        for py in paths:
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    found.add(node.module)
        return found

    for imp in _imports(list((app_dir / "proactive").rglob("*.py"))):
        assert not imp.startswith("app.reports"), f"Forbidden import in proactive/: {imp}"
    for imp in _imports([app_dir / "core" / "migrations_reviews.py"]):
        if imp.startswith("app."):
            assert imp.startswith("app.core"), f"Forbidden import in migrations_reviews.py: {imp}"
    for imp in _imports(list((app_dir / "reports").rglob("*.py"))):
        assert not imp.startswith("app.memory_consolidation"), f"Forbidden import in reports/: {imp}"
