"""M15L tests: Schedule/Notification Bug Fixes, Weekly Review Engine, Triage, Forget & AST."""

from __future__ import annotations

import ast
import json
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from app.agent.forget_tools import (
    execute_execute_forget_plan,
    execute_plan_forget_memory,
)
from app.agent.persona import create_persona, delete_persona
from app.agent.schemas import PersonaCreateRequest
from app.core.database import get_db_connection, init_db
from app.core.events import EventBus, NotificationAckedEvent
from app.goals.schemas import ReviewGoalCreate
from app.goals.service import create_goal, get_goal
from app.habits.entries_schemas import HabitEntryCreate
from app.habits.entries_service import create_habit_entry
from app.habits.schemas import HabitCreate
from app.habits.service import create_habit
from app.llm.base import LLMResponse
from app.main import app
from app.notifications.sync_hooks import bind_notification_schedule_sync
from app.reports.weekly_schemas import (
    WeeklyGoalApplyRequest,
    WeeklyReflectionUpdateRequest,
)
from app.reports.weekly_service import (
    apply_goal_proposal,
    generate_weekly_review,
    get_or_init_weekly_review,
    update_weekly_reflection,
)
from app.scheduler.schemas import ScheduleItemCreate, ScheduleItemUpdate
from app.scheduler.service import (
    create_schedule_item,
    delete_schedule_item,
    update_schedule_item,
)
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_m15l_schedule_postpone_resets_notified_and_sync_hooks_clear_badges(
    isolated_test_env: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = isolated_test_env
    await init_db(db_path)

    test_bus = EventBus()
    acked_events: list[NotificationAckedEvent] = []

    async def _cap_ack(ev: NotificationAckedEvent) -> None:
        acked_events.append(ev)

    test_bus.subscribe(NotificationAckedEvent, _cap_ack)
    bind_notification_schedule_sync(test_bus)
    monkeypatch.setattr("app.scheduler.service.event_bus", test_bus)

    async with get_db_connection(db_path) as db:
        r1 = await create_schedule_item(
            db,
            ScheduleItemCreate(kind="reminder", title="繳房租", start_at="2027-01-01T09:00:00", remind_at="2027-01-01T09:00:00"),
            emit_event=False,
        )
        r2 = await create_schedule_item(
            db,
            ScheduleItemCreate(kind="reminder", title="買濾心", start_at="2027-01-01T10:00:00", remind_at="2027-01-01T10:00:00"),
            emit_event=False,
        )
        r3 = await create_schedule_item(
            db,
            ScheduleItemCreate(kind="todo", title="已取消任務", start_at="2027-01-01T11:00:00", remind_at="2027-01-01T11:00:00"),
            emit_event=False,
        )
        await db.execute("UPDATE schedule_items SET notified_at = '2027-01-01T09:01:00' WHERE id = ?", (r1.id,))
        for sid, title in ((r1.id, "繳房租"), (r2.id, "買濾心"), (r3.id, "已取消任務")):
            await db.execute(
                "INSERT INTO notifications (source_type, source_id, title, message, status, created_at) VALUES ('reminder', ?, ?, '到期', 'pending', datetime('now'))",
                (sid, title),
            )
        await db.commit()

        # 1) Postponing r1 resets notified_at=NULL and dismisses old pending badge
        await update_schedule_item(db, r1.id, ScheduleItemUpdate(remind_at="2027-01-08T09:00:00", status="pending"), emit_event=True)
        row_r1 = await (await db.execute("SELECT notified_at FROM schedule_items WHERE id = ?", (r1.id,))).fetchone()
        assert row_r1 is not None and row_r1["notified_at"] is None
        n1 = await (await db.execute("SELECT status FROM notifications WHERE source_id = ?", (r1.id,))).fetchone()
        assert n1 is not None and n1["status"] == "dismissed"

        # 2) Deleting r2 dismisses its pending reminder notification
        assert await delete_schedule_item(db, r2.id, emit_event=True) is True
        n2 = await (await db.execute("SELECT status FROM notifications WHERE source_id = ?", (r2.id,))).fetchone()
        assert n2 is not None and n2["status"] == "dismissed"

        # 3) Cancelling r3 dismisses its pending reminder notification
        await update_schedule_item(db, r3.id, ScheduleItemUpdate(status="cancelled"), emit_event=True)
        n3 = await (await db.execute("SELECT status FROM notifications WHERE source_id = ?", (r3.id,))).fetchone()
        assert n3 is not None and n3["status"] == "dismissed"
        assert len(acked_events) == 3


@pytest.mark.asyncio
async def test_m15l_weekly_aggregation_ai_generate_preserves_reflection_and_applies_triage_and_goals(
    isolated_test_env: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = isolated_test_env
    await init_db(db_path)

    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()
    week_id = f"{iso_year}-W{iso_week:02d}"
    monday = date.fromisocalendar(iso_year, iso_week, 1)
    sunday = monday + timedelta(days=6)
    overdue_day = (today - timedelta(days=3)).isoformat()
    next_day = (sunday + timedelta(days=2)).isoformat()

    async with get_db_connection(db_path) as db:
        # Cross-year annual review for slow-think anchor
        cur = await db.execute(
            "INSERT INTO annual_reviews (review_year, start_date, end_date, companion_letter, reflection_synthesis_md) VALUES (?, '2026-01-01', '2026-12-31', '穩健前行不硬撐', '保護專注與睡眠')",
            (sunday.year - 1,),
        )
        await db.execute(
            "INSERT INTO annual_review_answers (review_id, question_id, answer_md) VALUES (?, 'A03', '規律閱讀讓我最充實')",
            (int(cur.lastrowid or 1),),
        )
        # M15J habit + entry
        book = await create_habit(db, HabitCreate(name="每日閱讀《說理》", unit="頁", target_per_day=25, total_target=300.0, initial_progress=40.0))
        await create_habit_entry(db, book.id, HabitEntryCreate(amount=25.0, log_date=today.isoformat(), summary="Ch.3 論證拆解"))
        # M15K parent-child goals
        parent_g = await create_goal(db, ReviewGoalCreate(target_year=sunday.year, title="建立寫作力", life_domain="self_growth"))
        child_g = await create_goal(db, ReviewGoalCreate(target_year=sunday.year, parent_goal_id=parent_g.id, title="讀完《說理》", life_domain="self_growth", goal_nature="habit"))
        # Completed schedule, pomodoro, overdue pending todos, and next week item
        await create_schedule_item(db, ScheduleItemCreate(kind="todo", title="本週已做完", start_at=f"{today.isoformat()}T09:00:00", status="done"), emit_event=False)
        await db.execute(
            "INSERT INTO pomodoro_sessions (task_title, duration_sec, status, started_at, ended_at) VALUES ('寫論文', 1500, 'completed', ?, ?)",
            (f"{today.isoformat()}T10:00:00", f"{today.isoformat()}T10:25:00"),
        )
        t_comp = await create_schedule_item(db, ScheduleItemCreate(kind="todo", title="逾期已完成", start_at=f"{overdue_day}T09:00:00", remind_at=f"{overdue_day}T09:00:00"), emit_event=False)
        t_upd = await create_schedule_item(db, ScheduleItemCreate(kind="todo", title="領論文 & 教授簽名", start_at=f"{overdue_day}T10:00:00", remind_at=f"{overdue_day}T10:00:00"), emit_event=False)
        t_post = await create_schedule_item(db, ScheduleItemCreate(kind="reminder", title="預約牙醫", start_at=f"{overdue_day}T11:00:00", remind_at=f"{overdue_day}T11:00:00"), emit_event=False)
        t_del = await create_schedule_item(db, ScheduleItemCreate(kind="todo", title="過時舊雜事", start_at=f"{overdue_day}T12:00:00", remind_at=f"{overdue_day}T12:00:00"), emit_event=False)
        await create_schedule_item(db, ScheduleItemCreate(kind="schedule", title="下週專題報告", start_at=f"{next_day}T14:00:00"), emit_event=False)
        await db.commit()

        # Init baseline + save user_reflection
        base = await get_or_init_weekly_review(db, week_id)
        assert base.stats.completed_todos >= 1
        assert base.stats.pomodoro_minutes == 25
        assert len(base.stats.habit_entry_highlights) == 1
        assert base.stats.habit_entry_highlights[0].total_progress == 65.0
        assert len(base.next_week_preview) == 1
        assert len(base.triage_proposals) == 4

        await update_weekly_reflection(db, week_id, WeeklyReflectionUpdateRequest(user_reflection="下週一定要保留手寫小記"))

        # Mock Worker LLM to verify anchor injection + reflection preservation
        captured_prompts: list[str] = []
        mock_llm = AsyncMock()

        async def _fake_chat(messages: list[dict[str, str]], **_: object) -> LLMResponse:
            captured_prompts.append(messages[-1]["content"])
            return LLMResponse(
                content=json.dumps({
                    "triage_proposals": [
                        {"schedule_id": t_upd.id, "suggested_action": "update", "suggested_title": "確認教授簽名（已領論文）", "reason": "複合待辦已完成一半"},
                    ],
                    "goal_proposals": [
                        {
                            "goal_id": child_g.id,
                            "goal_title": child_g.title,
                            "parent_title": parent_g.title,
                            "suggested_action": "update_note",
                            "suggested_note": "本週穩推 25 頁，維持節奏",
                            "anchor_check": "回應 A03 規律閱讀最充實，不硬撐",
                        },
                        {
                            "goal_id": parent_g.id,
                            "goal_title": parent_g.title,
                            "suggested_action": "adjust_pace",
                            "suggested_note": "先略過這條",
                            "anchor_check": "測試略過不改目標",
                        },
                    ],
                    "companion_summary": "### 這週很穩\n- 讀了 25 頁《說理》真不錯！",
                }, ensure_ascii=False)
            )

        mock_llm.chat.side_effect = _fake_chat
        monkeypatch.setattr("app.reports.weekly_service.get_llm_client_for_role", AsyncMock(return_value=mock_llm))

        gen = await generate_weekly_review(db, week_id)
        assert "規律閱讀讓我最充實" in captured_prompts[0]
        assert gen.user_reflection == "下週一定要保留手寫小記"
        assert "這週很穩" in gen.companion_summary
        assert gen.goal_proposals[0].anchor_check == "回應 A03 規律閱讀最充實，不硬撐"

        # Approve proposal 0 -> writes adjustment_log_json with actor='weekly_review'; dismiss proposal 1 -> untouched
        await apply_goal_proposal(db, week_id, WeeklyGoalApplyRequest(proposal_index=0, decision="approved"))
        await apply_goal_proposal(db, week_id, WeeklyGoalApplyRequest(proposal_index=1, decision="dismissed"))
        updated_child = await get_goal(db, child_g.id)
        untouched_parent = await get_goal(db, parent_g.id)
        assert updated_child is not None and updated_child.adjustment_log[-1].actor == "weekly_review"
        assert "規律閱讀" in updated_child.adjustment_log[-1].anchor_ref
        assert untouched_parent is not None and untouched_parent.status == "active"

    # Apply all 4 triage actions via REST API
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/reports/weekly/{week_id}/triage/apply",
            json={
                "actions": [
                    {"schedule_id": t_comp.id, "action": "complete"},
                    {"schedule_id": t_upd.id, "action": "update", "title": "確認教授簽名（已領論文）"},
                    {"schedule_id": t_post.id, "action": "postpone", "postpone_date": next_day},
                    {"schedule_id": t_del.id, "action": "delete"},
                ]
            },
        )
        assert res.status_code == 200, res.text
        assert res.json()["applied_count"] == 4

    async with get_db_connection(db_path) as db:
        rows = {
            int(r["id"]): dict(r)
            for r in await (await db.execute("SELECT id, title, status, remind_at FROM schedule_items")).fetchall()
        }
        assert rows[t_comp.id]["status"] == "done"
        assert rows[t_upd.id]["title"] == "確認教授簽名（已領論文）"
        assert str(rows[t_post.id]["remind_at"]).startswith(next_day)
        assert t_del.id not in rows


@pytest.mark.asyncio
async def test_m15l_delete_persona_safe_forget_and_ast_isolation(isolated_test_env: Path) -> None:
    db_path = isolated_test_env
    await init_db(db_path)
    async with get_db_connection(db_path) as db:
        p2 = await create_persona(db, PersonaCreateRequest(name="TempWeekly", content_md="Hi", is_active=False))
        await db.execute(
            """
            INSERT INTO weekly_reviews (week_id, start_date, end_date, persona_id, stats_json, companion_summary, user_reflection)
            VALUES ('2027-W01', '2027-01-04', '2027-01-10', ?, '{"pomodoro_minutes": 50}', '提到祕密代號X9', '想忘記祕密代號X9')
            """,
            (p2.id,),
        )
        await db.commit()

        assert await delete_persona(db, p2.id) is True
        wr_row = await (await db.execute("SELECT persona_id FROM weekly_reviews WHERE week_id = '2027-W01'")).fetchone()
        assert wr_row is not None and wr_row["persona_id"] is None

        plan = await execute_plan_forget_memory(db, topic="祕密代號X9")
        assert plan["counts"].get("weekly_reviews") == 1
        res = await execute_execute_forget_plan(
            db, plan_token=plan["plan_token"], user_explicitly_confirmed=True, user_message="確定永久遺忘祕密代號X9"
        )
        assert res["cleaned_verified"] is True
        after = await (
            await db.execute("SELECT stats_json, user_reflection, companion_summary FROM weekly_reviews WHERE week_id = '2027-W01'")
        ).fetchone()
        assert after is not None and "50" in str(after["stats_json"])
        assert after["user_reflection"] == "" and after["companion_summary"] == ""

    app_root = Path(__file__).resolve().parents[1] / "app"

    def _imports(directory: Path) -> set[str]:
        mods: set[str] = set()
        for py in directory.rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    mods.update(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods.add(node.module)
        return mods

    assert not any(m.startswith("app.reports") for m in _imports(app_root / "proactive"))
    assert not any(m.startswith("app.proactive") for m in _imports(app_root / "reports"))
    assert not any(m.startswith("app.reports") for m in _imports(app_root / "agent"))
    forbidden = "memory_" + "consolidation"
    for py in (app_root / "agent").glob("*.py"):
        assert forbidden not in py.read_text(encoding="utf-8"), f"Forbidden token in {py.name}"
