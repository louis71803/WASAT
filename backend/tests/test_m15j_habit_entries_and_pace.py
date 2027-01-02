"""Milestone 15J automated tests: habit_entries 1:1 sync, dynamic pace, Agent tools, stats, safe forget, and AST."""

from __future__ import annotations

import ast
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.tool_receipts import build_tool_receipt
from app.agent.tools import dispatch_agent_tool
from app.core.database import get_db_connection, init_db
from app.habits.entries_schemas import HabitEntryCreate, HabitEntryUpdate
from app.habits.entries_service import (
    archive_habit_completed,
    create_habit_entry,
    delete_habit_entry,
    get_habit_growth_stats,
    update_habit_entry,
)
from app.habits.schemas import HabitCreate, HabitLogCreate
from app.habits.service import (
    create_habit,
    delete_habit_log,
    get_habit,
    get_habits_heatmap,
    log_habit_checkin,
)
from app.main import app
from app.settings.schemas import AppSettingsUpdate
from app.settings.service import update_settings
from app.web_radar.firewall import is_mutation_blocked_after_web
from fastapi.testclient import TestClient

WASAT_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.asyncio
async def test_1_entries_logs_one_to_one_sync_fractional_and_legacy_compat(isolated_test_env: Path) -> None:
    """Verify 1:1 sync across create/edit/delete/undo, 0.5 floor >= 1, and zero double-counting with legacy logs."""
    await init_db(isolated_test_env)
    fixed_utc = datetime(2026, 12, 20, 4, 0, 0, tzinfo=UTC)  # 12:00 Asia/Taipei

    async with get_db_connection(isolated_test_env) as db:
        h = await create_habit(db, HabitCreate(name="慢跑", icon="🏃", unit="公里", target_per_day=5))

        # 1) Legacy pure check-in without habit_entries (10 km)
        legacy = await log_habit_checkin(db, h.id, HabitLogCreate(count=10, note="舊紀錄"), now_utc=fixed_utc)
        assert legacy is not None

        # 2) Fractional 0.5 km entry -> habit_logs.count floors to >=1 so heatmap/streak stay active
        c1 = await create_habit_entry(
            db, h.id, HabitEntryCreate(amount=0.5, summary="輕鬆恢復跑"), now_utc=fixed_utc
        )
        assert c1 is not None
        assert c1.entry.habit_log_id is not None
        assert c1.habit.total_progress == 10.5
        assert c1.habit.today_amount == 10.5
        log_row = await (await db.execute("SELECT count FROM habit_logs WHERE id = ?", (c1.entry.habit_log_id,))).fetchone()
        assert log_row is not None and int(log_row["count"]) == 1

        hm = await get_habits_heatmap(db, days=7, habit_id=h.id, now_utc=fixed_utc)
        assert hm.cells[-1].level >= 1

        # 3) Edit entry amount 0.5 -> 4.2 syncs paired habit_logs.count == 4
        upd = await update_habit_entry(db, c1.entry.id, HabitEntryUpdate(amount=4.2, summary="調整里程"))
        assert upd is not None and upd.amount == 4.2
        log_row2 = await (await db.execute("SELECT count, note FROM habit_logs WHERE id = ?", (c1.entry.habit_log_id,))).fetchone()
        assert log_row2 is not None and int(log_row2["count"]) == 4 and str(log_row2["note"]) == "調整里程"
        after_edit = await get_habit(db, h.id, now_utc=fixed_utc)
        assert after_edit is not None and after_edit.total_progress == 14.2

        # 4) Reverse undo via delete_habit_log deletes paired entry, leaving legacy log untouched
        assert await delete_habit_log(db, c1.entry.habit_log_id) is True
        ent_gone = await (await db.execute("SELECT id FROM habit_entries WHERE id = ?", (c1.entry.id,))).fetchone()
        assert ent_gone is None
        after_undo = await get_habit(db, h.id, now_utc=fixed_utc)
        assert after_undo is not None and after_undo.total_progress == 10.0

        # 5) Delete entry deletes its paired habit_logs row cleanly
        c2 = await create_habit_entry(db, h.id, HabitEntryCreate(amount=3.0, summary="夜跑"), now_utc=fixed_utc)
        assert c2 is not None and c2.entry.habit_log_id is not None
        assert await delete_habit_entry(db, c2.entry.id) is True
        log_gone = await (await db.execute("SELECT id FROM habit_logs WHERE id = ?", (c2.entry.habit_log_id,))).fetchone()
        assert log_gone is None


@pytest.mark.asyncio
async def test_2_finite_target_dynamic_pace_two_tier_eta_and_archive(isolated_test_env: Path) -> None:
    """Verify deterministic pace math, two-tier streak protection, ETA without end_date, and archive."""
    await init_db(isolated_test_env)
    fixed_utc = datetime(2026, 12, 20, 4, 0, 0, tzinfo=UTC)  # local today = 2026-12-20
    today = date(2026, 12, 20)
    end_iso = (today + timedelta(days=9)).isoformat()  # D_incl = 10, D_next = 9

    async with get_db_connection(isolated_test_env) as db:
        book = await create_habit(
            db,
            HabitCreate(
                name="每日閱讀《說理》",
                icon="📚",
                unit="頁",
                target_per_day=25,
                end_date=end_iso,
                log_schema_hint="reading",
                total_target=300,
                initial_progress=50,
            ),
        )
        # Before logging: R_start = 250 / 10 days = 25 pages/day
        init_h = await get_habit(db, book.id, now_utc=fixed_utc)
        assert init_h is not None
        assert init_h.total_progress == 50.0
        assert init_h.suggested_today == 25
        assert init_h.today_checked_in is False
        assert init_h.today_goal_met is False

        # Under-target check-in (10 pages): streak alive (today_checked_in=True), tomorrow adjusts to ceil(240/9)=27
        r1 = await create_habit_entry(db, book.id, HabitEntryCreate(amount=10, summary="Ch.2"), now_utc=fixed_utc)
        assert r1 is not None
        assert r1.habit.today_checked_in is True
        assert r1.habit.today_goal_met is False
        assert r1.habit.current_streak == 1
        assert r1.habit.suggested_today == 25
        assert r1.habit.suggested_tomorrow == 27

        # Ahead check-in (+30 pages -> today 40, total 90, remaining 210): tomorrow drops to ceil(210/9)=24
        r2 = await create_habit_entry(db, book.id, HabitEntryCreate(amount=30, summary="Ch.3"), now_utc=fixed_utc)
        assert r2 is not None
        assert r2.habit.today_goal_met is True
        assert r2.habit.total_progress == 90.0
        assert r2.habit.suggested_tomorrow == 24

        # Finish remaining 210 pages -> is_total_completed=True & archive preserves notes
        r3 = await create_habit_entry(db, book.id, HabitEntryCreate(progress_to=300, summary="完讀！"), now_utc=fixed_utc)
        assert r3 is not None
        assert r3.amount_logged == 210.0
        assert r3.habit.is_total_completed is True
        assert r3.habit.progress_pct == 100.0
        assert r3.habit.suggested_today == 0

        archived = await archive_habit_completed(db, book.id, now_utc=fixed_utc)
        assert archived is not None and archived.archived is True and archived.completed_at is not None

        # Finite target WITHOUT end_date computes estimated_finish_date
        no_end = await create_habit(
            db,
            HabitCreate(name="論文閱讀清單", unit="篇", target_per_day=2, total_target=10, initial_progress=2),
        )
        eta_h = await get_habit(db, no_end.id, now_utc=fixed_utc)
        assert eta_h is not None
        assert eta_h.estimated_finish_date == (today + timedelta(days=4)).isoformat()


@pytest.mark.asyncio
async def test_3_agent_log_history_stats_toggle_firewall_and_receipts(isolated_test_env: Path) -> None:
    """Verify Agent log_habit (progress_to + guard), get_habit_history, stats, toggle block, firewall, and receipts."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        book = await create_habit(
            db,
            HabitCreate(
                name="閱讀《說理》", icon="📚", unit="頁", target_per_day=20,
                log_schema_hint="reading", total_target=320, initial_progress=100,
            ),
        )

        # 1) progress_to=142 computes exact delta +42 and persists metrics/notes
        out = await dispatch_agent_tool(
            db,
            "log_habit",
            {
                "habit_name": "說理",
                "progress_to": 142,
                "summary": "Ch.4 論證結構",
                "content_md": "學習如何拆解主張與證據。",
                "metrics": {"pages": 42, "focus_score": 9},
                "tags": ["邏輯", "寫作"],
            },
            channel="discord",
        )
        assert out.data["status"] == "logged"
        assert out.data["amount_logged"] == 42.0
        assert out.data["total_progress"] == 142.0
        assert out.data["total_target"] == 320.0
        assert out.data["entry"]["source"] == "discord"

        receipt = build_tool_receipt("log_habit", {"habit_name": "說理"}, json.dumps(out.data, ensure_ascii=False))
        assert receipt is not None and receipt.status == "ok"
        assert "+42頁" in receipt.detail and "142/320" in receipt.detail

        # 2) Backward progress_to guard rejects <= current_total without negative write
        bad = await dispatch_agent_tool(db, "log_habit", {"habit_name": "說理", "progress_to": 120})
        assert bad.data["status"] == "error"

        # 3) get_habit_history retrieves notes by keyword
        hist = await dispatch_agent_tool(db, "get_habit_history", {"habit_name": "說理", "keyword": "論證"})
        assert hist.data["status"] == "ok"
        assert hist.data["count"] == 1
        assert hist.data["entries"][0]["summary"] == "Ch.4 論證結構"

        # 4) Growth stats auto-discovers numeric metrics_json series
        stats = await get_habit_growth_stats(db, book.id, weeks=8)
        assert stats is not None and len(stats.weekly_trend) == 8
        metric_keys = {s.key for s in stats.metric_series}
        assert {"pages", "focus_score"}.issubset(metric_keys)

        # 5) Feature toggle blocks both log_habit and get_habit_history
        await update_settings(db, AppSettingsUpdate(feature_habits_enabled=False))
        blocked_hist = await dispatch_agent_tool(db, "get_habit_history", {"habit_name": "說理"})
        assert "已停用" in str(blocked_hist.data.get("error", ""))
        await update_settings(db, AppSettingsUpdate(feature_habits_enabled=True))

    # 6) Firewall locks write tools but leaves get_habit_history read-only
    assert is_mutation_blocked_after_web("log_habit") is True
    assert is_mutation_blocked_after_web("create_habit") is True
    assert is_mutation_blocked_after_web("get_habit_history") is False


@pytest.mark.asyncio
async def test_4_safe_forget_scrubs_entry_text_while_preserving_counts(isolated_test_env: Path) -> None:
    """Safe forget clears matched habit_entries text/metrics/tags while preserving amount and habit_logs.count."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        h = await create_habit(db, HabitCreate(name="每日閱讀", unit="頁", target_per_day=10))
        created = await create_habit_entry(
            db,
            h.id,
            HabitEntryCreate(
                amount=15,
                summary="討論赤壁秘密章節",
                content_md="關於赤壁秘密的讀書反思筆記",
                metrics={"note_code": "赤壁秘密"},
                tags=["赤壁秘密"],
            ),
        )
        assert created is not None

        plan = await plan_forget_memory(db, topic="赤壁秘密")
        assert plan["counts"]["habit_entries"] == 1
        res = await execute_forget_plan(db, plan["plan_token"], confirmed=True)
        assert res["cleaned_verified"] is True
        assert res["deleted_counts"]["habit_entries"] == 1

        ent_row = await (await db.execute("SELECT * FROM habit_entries WHERE id = ?", (created.entry.id,))).fetchone()
        log_row = await (await db.execute("SELECT count, note FROM habit_logs WHERE id = ?", (created.entry.habit_log_id,))).fetchone()
        assert ent_row is not None and float(ent_row["amount"]) == 15.0
        assert str(ent_row["summary"]) == "" and str(ent_row["content_md"]) == ""
        assert str(ent_row["tags_json"]) == "[]" and str(ent_row["metrics_json"]) == "{}"
        assert log_row is not None and int(log_row["count"]) == 15 and str(log_row["note"]) == ""


def test_5_entries_rest_api_and_ast_boundaries(isolated_test_env: Path) -> None:
    """Verify REST endpoints for entries/stats/archive and strict habits/ -> core/ AST boundary."""
    with TestClient(app) as client:
        h = client.post(
            "/api/v1/habits",
            json={"name": "重訓課表", "unit": "組", "target_per_day": 5, "log_schema_hint": "workout"},
        ).json()
        hid = h["id"]

        e_res = client.post(
            f"/api/v1/habits/{hid}/entries",
            json={"amount": 5, "summary": "深蹲 80kg 5x5", "metrics": {"weight_kg": 80}},
        )
        assert e_res.status_code == 201
        eid = e_res.json()["entry"]["id"]

        listed = client.get(f"/api/v1/habits/{hid}/entries?keyword=深蹲")
        assert listed.status_code == 200 and len(listed.json()) == 1

        patched = client.patch(f"/api/v1/habits/entries/{eid}", json={"amount": 6, "summary": "深蹲 85kg 6x5"})
        assert patched.status_code == 200 and patched.json()["amount"] == 6.0

        stats = client.get(f"/api/v1/habits/{hid}/stats")
        assert stats.status_code == 200 and stats.json()["total_amount"] == 6.0

        arch = client.post(f"/api/v1/habits/{hid}/archive")
        assert arch.status_code == 200 and arch.json()["archived"] is True

        deleted = client.delete(f"/api/v1/habits/entries/{eid}")
        assert deleted.status_code == 204

    app_dir = WASAT_ROOT / "backend" / "app"
    for py_file in (app_dir / "habits").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app."):
                assert node.module.startswith(("app.core", "app.habits")), f"Forbidden import in {py_file.name}: {node.module}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("app."):
                        assert alias.name.startswith(("app.core", "app.habits")), f"Forbidden import in {py_file.name}: {alias.name}"
