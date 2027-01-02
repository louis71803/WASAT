"""M15K tests: 6x3 Goal Tree, Habit Progress, Slow-Think Anchor Guard, Safe Forget & AST."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from app.agent.forget_tools import (
    execute_execute_forget_plan,
    execute_plan_forget_memory,
)
from app.agent.goal_tools import TurnGoalGuardState
from app.agent.history import persist_tool_result_message
from app.agent.tools import dispatch_agent_tool
from app.core.database import get_db_connection, init_db
from app.core.migrations_reviews import migrate_review_goals_6x3
from app.decision.parser import parse_turn_decision
from app.decision.schemas import ALL_TOOL_DOMAINS
from app.goals.anchor import build_goal_reflection_anchor
from app.goals.schemas import ReviewGoalCreate, ReviewGoalUpdate
from app.goals.service import create_goal, delete_goal, get_goal, update_goal
from app.habits.entries_schemas import HabitEntryCreate
from app.habits.entries_service import create_habit_entry
from app.habits.schemas import HabitCreate
from app.habits.service import create_habit
from app.main import app
from app.web_radar.firewall import is_mutation_blocked_after_web
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_m15k_migration_backfill_and_2level_tree_invariants(tmp_path: Path) -> None:
    db_path = tmp_path / "m15k_tree.db"
    await init_db(db_path)
    async with get_db_connection(db_path) as db:
        await db.execute(
            """
            INSERT INTO review_goals (target_year, title, category, goal_type, status, created_at, updated_at)
            VALUES
              (2027, '考取證照', '工作與學習', 'annual_goal', 'active', datetime('now'), datetime('now')),
              (2027, '存緊急預備金', '財務理財', 'annual_goal', 'completed', datetime('now'), datetime('now')),
              (2027, '每週慢跑', '運動與健康', 'keep_practice', 'active', datetime('now'), datetime('now')),
              (2027, '嘗試手作課', '生活與日常', 'monthly_experiment', 'active', datetime('now'), datetime('now'))
            """
        )
        await db.execute("DELETE FROM app_settings WHERE key = 'migration_review_goals_6x3_v1'")
        await db.commit()
        await migrate_review_goals_6x3(db)

        rows = await (await db.execute("SELECT title, life_domain, goal_nature, progress_current FROM review_goals ORDER BY id")).fetchall()
        by_title = {r["title"]: dict(r) for r in rows}
        assert by_title["考取證照"]["life_domain"] == "career_study"
        assert by_title["考取證照"]["goal_nature"] == "milestone"
        assert by_title["存緊急預備金"]["life_domain"] == "finance_assets"
        assert by_title["存緊急預備金"]["progress_current"] == 1
        assert by_title["每週慢跑"]["life_domain"] == "health_energy"
        assert by_title["每週慢跑"]["goal_nature"] == "habit"
        assert by_title["嘗試手作課"]["life_domain"] == "lifestyle_mind"
        assert by_title["嘗試手作課"]["goal_nature"] == "exploration"

        parent = await create_goal(db, ReviewGoalCreate(target_year=2027, title="斬獲理想職位", life_domain="career_study"))
        child = await create_goal(db, ReviewGoalCreate(target_year=2027, parent_goal_id=parent.id, title="刷題 30 題", life_domain="career_study"))
        other = await create_goal(db, ReviewGoalCreate(target_year=2027, title="健康生活", life_domain="health_energy"))

        with pytest.raises(ValueError, match="不能將自己"):
            await update_goal(db, parent.id, ReviewGoalUpdate(parent_goal_id=parent.id))
        with pytest.raises(ValueError, match="兩層"):
            await create_goal(db, ReviewGoalCreate(target_year=2027, parent_goal_id=child.id, title="孫節點"))
        with pytest.raises(ValueError, match="已有子行動"):
            await update_goal(db, parent.id, ReviewGoalUpdate(parent_goal_id=other.id))
        with pytest.raises(ValueError, match="相同年度"):
            await create_goal(db, ReviewGoalCreate(target_year=2028, parent_goal_id=parent.id, title="跨年子行動"))

        assert await delete_goal(db, parent.id, cascade_children=False) is True
        reloaded_child = await get_goal(db, child.id)
        assert reloaded_child is not None
        assert reloaded_child.parent_goal_id is None

        p2 = await create_goal(db, ReviewGoalCreate(target_year=2027, title="母目標二", life_domain="self_growth"))
        c2 = await create_goal(db, ReviewGoalCreate(target_year=2027, parent_goal_id=p2.id, title="子行動二", life_domain="self_growth"))
        assert await delete_goal(db, p2.id, cascade_children=True) is True
        assert await get_goal(db, c2.id) is None


@pytest.mark.asyncio
async def test_m15k_batch_tree_idempotent_links_and_habit_progress(isolated_test_env: Path) -> None:
    db_path = isolated_test_env
    await init_db(db_path)
    async with get_db_connection(db_path) as db:
        book_habit = await create_habit(
            db,
            HabitCreate(
                name="每日閱讀《說理》",
                unit="頁",
                target_per_day=25,
                total_target=300.0,
                initial_progress=40.0,
                log_schema_hint="reading",
            ),
        )
        await create_habit_entry(db, book_habit.id, HabitEntryCreate(amount=20.0, summary="Ch.2 論證結構"))

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/reports/goals/batch-tree",
            json={
                "target_year": 2027,
                "title": "深耕邏輯與寫作力",
                "life_domain": "self_growth",
                "goal_nature": "milestone",
                "children": [
                    {"title": "讀完《說理》", "goal_nature": "habit", "goal_type": "keep_practice"},
                    {"title": "發表 3 篇長文", "goal_nature": "milestone", "progress_target": 3},
                ],
            },
        )
        assert res.status_code == 201, res.text
        tree = res.json()
        assert len(tree["children"]) == 2
        read_child_id = tree["children"][0]["id"]

        s1 = await client.post(f"/api/v1/reports/goals/{read_child_id}/link-schedule", json={"remind_at": "2027-06-30"})
        s2 = await client.post(f"/api/v1/reports/goals/{read_child_id}/link-schedule", json={"remind_at": "2027-06-30"})
        assert s1.status_code == 200 and s2.status_code == 200
        assert s1.json()["linked_schedule_id"] == s2.json()["linked_schedule_id"]

        h_link = await client.post(
            f"/api/v1/reports/goals/{read_child_id}/link-habit",
            json={"existing_habit_id": book_habit.id},
        )
        assert h_link.status_code == 200, h_link.text
        assert h_link.json()["linked_habit_id"] == book_habit.id

        listed = await client.get("/api/v1/reports/goals?year=2027&as_tree=true&include_habit_progress=true")
        assert listed.status_code == 200
        roots = listed.json()
        assert len(roots) == 1
        summary = roots[0]["children"][0]["linked_habit_summary"]
        assert summary is not None
        assert summary["habit_id"] == book_habit.id
        assert summary["total_progress"] == 60.0
        assert summary["total_target"] == 300.0
        assert summary["progress_pct"] == 20.0


@pytest.mark.asyncio
async def test_m15k_cross_year_anchor_and_agent_read_before_write_guard(tmp_path: Path) -> None:
    db_path = tmp_path / "m15k_guard.db"
    await init_db(db_path)
    async with get_db_connection(db_path) as db:
        cur = await db.execute(
            """
            INSERT INTO annual_reviews (review_year, start_date, end_date, companion_letter, reflection_synthesis_md, generated_at, updated_at)
            VALUES (2026, '2026-01-01', '2026-12-31', '親愛的你，今年學會不硬撐了。', '核心線索：保護睡眠與專注深度。', datetime('now'), datetime('now'))
            """
        )
        review_id = int(cur.lastrowid or 1)
        await db.execute(
            "INSERT INTO annual_review_answers (review_id, question_id, answer_md, updated_at) VALUES (?, 'A03', '規律慢跑讓我電量最穩，熬夜最透支', datetime('now'))",
            (review_id,),
        )
        await db.commit()

        anchor = await build_goal_reflection_anchor(db, 2027)
        assert anchor.has_reflection_data is True
        assert anchor.source_review_year == 2026
        assert anchor.answers_count == 1
        assert "規律慢跑讓我電量最穩" in anchor.summary_markdown
        assert "學會不硬撐了" in anchor.summary_markdown
        assert "保護睡眠與專注深度" in anchor.summary_markdown

        guard = TurnGoalGuardState()
        blocked = await dispatch_agent_tool(
            db,
            "create_review_goal",
            {
                "target_year": 2027,
                "title": "不熬夜早睡計畫",
                "life_domain": "health_energy",
                "goal_nature": "habit",
                "anchor_rationale": "回應 A03 避免熬夜透支",
            },
            goal_guard=guard,
        )
        assert blocked.data["ok"] is False
        assert blocked.data["status"] == "anchor_read_required"

        read_res = await dispatch_agent_tool(
            db, "get_goals_and_reflection_anchor", {"target_year": 2027}, goal_guard=guard
        )
        assert read_res.data["ok"] is True
        assert 2027 in guard.read_years

        created = await dispatch_agent_tool(
            db,
            "create_review_goal",
            {
                "target_year": 2027,
                "title": "不熬夜早睡計畫",
                "life_domain": "health_energy",
                "goal_nature": "habit",
                "anchor_rationale": "回應 2026 A03 避免熬夜透支",
            },
            goal_guard=guard,
        )
        assert created.data["ok"] is True
        goal_id = created.data["goal"]["id"]
        assert created.data["goal"]["adjustment_log"][0]["actor"] == "agent"

        c_cur = await db.execute(
            "INSERT INTO conversations (title, channel, created_at, updated_at) VALUES ('Goal Chat', 'web', datetime('now'), datetime('now'))"
        )
        conv_id = int(c_cur.lastrowid or 1)
        await db.commit()
        await persist_tool_result_message(db, conv_id, "call_1", "get_goals_and_reflection_anchor", read_res.data)

        next_turn_guard = TurnGoalGuardState()
        updated = await dispatch_agent_tool(
            db,
            "update_review_goal",
            {
                "goal_id": goal_id,
                "status": "adjusted",
                "anchor_rationale": "配合總結信節奏放寬至 23:30 前入睡",
            },
            conversation_id=conv_id,
            goal_guard=next_turn_guard,
        )
        assert updated.data["ok"] is True
        assert updated.data["goal"]["status"] == "adjusted"
        assert len(updated.data["goal"]["adjustment_log"]) == 2

        assert is_mutation_blocked_after_web("update_review_goal") is True
        assert is_mutation_blocked_after_web("create_review_goal") is True
        assert is_mutation_blocked_after_web("get_goals_and_reflection_anchor") is False
        assert "goal" in ALL_TOOL_DOMAINS
        parsed = parse_turn_decision(json.dumps({"tool_domains": ["north_star", "goals"], "confidence": 0.9}))
        assert parsed.tool_domains == ["goal"]


@pytest.mark.asyncio
async def test_m15k_safe_forget_unlinks_children_and_scans_adjustment_log(tmp_path: Path) -> None:
    db_path = tmp_path / "m15k_forget.db"
    await init_db(db_path)
    async with get_db_connection(db_path) as db:
        parent = await create_goal(
            db,
            ReviewGoalCreate(target_year=2027, title="祕密計畫母目標", life_domain="relationships"),
            actor="agent",
            reason="為了前任阿明調整方向",
        )
        child = await create_goal(
            db,
            ReviewGoalCreate(target_year=2027, parent_goal_id=parent.id, title="一般日常運動子行動", life_domain="health_energy"),
        )
        plan = await execute_plan_forget_memory(db, topic="前任阿明")
        assert plan["counts"].get("review_goals") == 1
        exec_res = await execute_execute_forget_plan(
            db,
            plan_token=plan["plan_token"],
            user_explicitly_confirmed=True,
            user_message="確定永久遺忘前任阿明",
        )
        assert exec_res["cleaned_verified"] is True
        assert await get_goal(db, parent.id) is None
        surviving_child = await get_goal(db, child.id)
        assert surviving_child is not None
        assert surviving_child.parent_goal_id is None


def test_m15k_ast_boundaries_and_forbidden_token_scan() -> None:
    app_root = Path(__file__).resolve().parents[1] / "app"

    def _imported_modules(directory: Path) -> set[str]:
        mods: set[str] = set()
        for py in directory.glob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    mods.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods.add(node.module)
        return mods

    for mod in _imported_modules(app_root / "goals"):
        if mod.startswith("app."):
            assert mod.split(".")[1] in {"core", "goals"}, f"goals/ forbidden import: {mod}"
    for mod in _imported_modules(app_root / "habits"):
        if mod.startswith("app."):
            assert mod.split(".")[1] in {"core", "habits"}, f"habits/ forbidden import: {mod}"
    assert not any(m.startswith("app.reports") for m in _imported_modules(app_root / "agent"))
    assert not any(m.startswith("app.reports") for m in _imported_modules(app_root / "proactive"))

    forbidden = "memory_" + "consolidation"
    for py in (app_root / "agent").glob("*.py"):
        assert forbidden not in py.read_text(encoding="utf-8"), f"Forbidden token in {py.name}"
