"""Milestone 15H-1 automated tests: Firefly native reports, FX math, zero-double-counting investments, monthly/annual reviews, goals, safe forget, and AST boundaries."""

from __future__ import annotations

import ast
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from app.agent.forget_service import execute_forget_plan, plan_forget_memory
from app.agent.persona import create_persona, delete_persona
from app.agent.schemas import PersonaCreateRequest
from app.core.database import get_db_connection, init_db
from app.core.events import HabitChangedEvent, ScheduleChangedEvent, event_bus
from app.finance.firefly_reports import (
    build_monthly_financial_bundle,
    clear_firefly_report_cache,
)
from app.finance.fx_rates import (
    convert_to_base_decimal,
    get_fx_rates,
    update_manual_fx_rates,
)
from app.finance.investment_valuation import evaluate_investments_for_month
from app.finance.investments import (
    create_investment_account,
    list_investment_accounts,
    upsert_asset_snapshot,
)
from app.finance.report_schemas import AssetSnapshotUpsert, InvestmentAccountCreate
from app.llm.base import LLMResponse
from app.llm.factory import set_llm_client_override
from app.main import app
from fastapi.testclient import TestClient

MOCK_FF = "http://mock-firefly.local:18080"
WASAT_ROOT = Path(__file__).resolve().parents[2]


class _MockWorkerLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls = 0

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: Any = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.calls += 1
        return LLMResponse(content=self.reply, model="mock-worker")


async def _seed_firefly_settings(db: Any, currency: str = "TWD") -> None:
    for key, val in (
        ("firefly_base_url", MOCK_FF),
        ("firefly_api_token", "mock-pat-12345678"),
        ("currency", currency),
    ):
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES (?, ?, 0)",
            (key, val),
        )
    await db.commit()


@pytest.mark.asyncio
@respx.mock
async def test_1_firefly_negative_signs_zero_currency_filter_and_low_base_protection(
    isolated_test_env: Path,
) -> None:
    """Negative spent/net-worth signs parsed cleanly, CNY 0/0/0 filtered out, low base flagged."""
    await init_db(isolated_test_env)
    respx.get("https://open.er-api.com/v6/latest/TWD").mock(
        return_value=httpx.Response(200, json={"rates": {"TWD": 1, "USD": 0.03125, "CNY": 0.22}})
    )

    def _summary_handler(request: httpx.Request) -> httpx.Response:
        start = request.url.params.get("start", "")
        if start.startswith("2026-11"):
            return httpx.Response(
                200,
                json={
                    "spent-in-TWD": {"currency_code": "TWD", "monetary_value": "-243631.00", "value_parsed": "-NT$243,631"},
                    "earned-in-TWD": {"currency_code": "TWD", "monetary_value": "180000.00"},
                    "balance-in-TWD": {"currency_code": "TWD", "monetary_value": "-63631.00"},
                    "net-worth-in-TWD": {"currency_code": "TWD", "monetary_value": "-15000.00"},
                    "spent-in-CNY": {"currency_code": "CNY", "monetary_value": "0.00"},
                    "earned-in-CNY": {"currency_code": "CNY", "monetary_value": "0.00"},
                    "balance-in-CNY": {"currency_code": "CNY", "monetary_value": "0.00"},
                    "net-worth-in-CNY": {"currency_code": "CNY", "monetary_value": "0.00"},
                },
            )
        if start.startswith("2026-10"):
            return httpx.Response(
                200,
                json={
                    "spent-in-TWD": {"currency_code": "TWD", "monetary_value": "-1000.00"},
                    "earned-in-TWD": {"currency_code": "TWD", "monetary_value": "50000.00"},
                    "balance-in-TWD": {"currency_code": "TWD", "monetary_value": "49000.00"},
                    "net-worth-in-TWD": {"currency_code": "TWD", "monetary_value": "49000.00"},
                },
            )
        return httpx.Response(200, json={})

    respx.get(f"{MOCK_FF}/api/v1/summary/basic").mock(side_effect=_summary_handler)
    respx.get(f"{MOCK_FF}/api/v1/insight/expense/category").mock(
        return_value=httpx.Response(
            200,
            json=[{"id": "1", "name": "房租", "difference": "-240000.00", "currency_code": "TWD"}],
        )
    )
    respx.get(f"{MOCK_FF}/api/v1/insight/expense/no-category").mock(
        return_value=httpx.Response(
            200,
            json=[{"id": "0", "name": "", "difference": "-3631.00", "currency_code": "TWD"}],
        )
    )

    async with get_db_connection(isolated_test_env) as db:
        await _seed_firefly_settings(db, currency="TWD")
        bundle = await build_monthly_financial_bundle(db, "2026-11", history_months=3, bypass_cache=True)

    assert bundle["firefly_available"] is True
    stats = bundle["currency_stats"]
    assert [s["currency"] for s in stats] == ["TWD"]  # CNY 0/0/0 filtered out!
    twd = stats[0]
    assert twd["total_spent"] == 243631.0
    assert twd["net_savings"] == -63631.0
    assert twd["is_low_base_comparison"] is True
    assert "基期" in (twd["change_vs_last_month_note"] or "")
    assert twd["top_categories"][0]["name"] == "房租"
    assert twd["top_categories"][1]["name"] == "未分類"
    # Negative net worth preserved (never abs())
    assert bundle["consolidated"]["firefly_net_worth_base"] == -15000.0


@pytest.mark.asyncio
@respx.mock
async def test_2_fx_rates_division_direction_manual_override_and_offline_degradation(
    isolated_test_env: Path,
) -> None:
    """Verify 1 BASE = rates[CUR] CUR uses division, manual override wins, offline falls back cleanly."""
    await init_db(isolated_test_env)
    respx.get("https://open.er-api.com/v6/latest/TWD").mock(
        return_value=httpx.Response(200, json={"rates": {"TWD": 1, "USD": 0.03125, "EUR": 0.025}})
    )

    async with get_db_connection(isolated_test_env) as db:
        await _seed_firefly_settings(db, currency="TWD")
        snap = await get_fx_rates(db, force_refresh=True)
        assert snap.is_stale is False
        # 1 USD = 32 TWD -> 100 USD MUST be 3200 TWD (NOT 3.125!)
        assert convert_to_base_decimal(Decimal(100), "USD", snap) == Decimal(3200)
        assert convert_to_base_decimal(Decimal(10), "EUR", snap) == Decimal(400)
        # Exotic unknown currency returns None (never raises 500)
        assert convert_to_base_decimal(Decimal(50), "XYZ", snap) is None

        # Manual override takes highest precedence
        await update_manual_fx_rates(db, {"USD": "33.50"})
        snap_manual = await get_fx_rates(db)
        assert convert_to_base_decimal(Decimal(100), "USD", snap_manual) == Decimal("3350.00")

        # Offline timeout falls back to stale cache without crashing
        respx.get("https://open.er-api.com/v6/latest/TWD").mock(side_effect=httpx.ConnectTimeout("offline"))
        snap_offline = await get_fx_rates(db, force_refresh=True)
        assert snap_offline.is_stale is True
        assert convert_to_base_decimal(Decimal(10), "EUR", snap_offline) == Decimal(400)

        # Offline base currency switch triangulation (cached base TWD -> now USD)
        respx.get("https://open.er-api.com/v6/latest/USD").mock(side_effect=httpx.ConnectTimeout("offline"))
        snap_tri = await get_fx_rates(db, base_currency="USD", force_refresh=True)
        # 10 EUR = 400 TWD = 12.5 USD
        assert convert_to_base_decimal(Decimal(10), "EUR", snap_tri) == Decimal("12.5")


@pytest.mark.asyncio
@respx.mock
async def test_3_multi_account_investments_zero_double_counting_all_4_edge_cases(
    isolated_test_env: Path,
) -> None:
    """Verify cost_basis_override vs C_FF delta, USD FX equivalence, expense/currency guards, and missing snapshots."""
    await init_db(isolated_test_env)
    respx.get("https://open.er-api.com/v6/latest/TWD").mock(
        return_value=httpx.Response(200, json={"rates": {"TWD": 1, "USD": 0.03125}})
    )
    respx.get(f"{MOCK_FF}/api/v1/accounts").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "10",
                        "attributes": {
                            "name": "台股證券",
                            "currency_code": "TWD",
                            "current_balance": "300000.00",
                            "include_net_worth": True,
                            "active": True,
                        },
                    },
                    {
                        "id": "20",
                        "attributes": {
                            "name": "美股複委託",
                            "currency_code": "USD",
                            "current_balance": "10000.00",
                            "include_net_worth": True,
                            "active": True,
                        },
                    },
                ],
                "meta": {"pagination": {"total_pages": 1}},
            },
        )
    )

    async with get_db_connection(isolated_test_env) as db:
        await _seed_firefly_settings(db, currency="TWD")
        fx_snap = await get_fx_rates(db, force_refresh=True)

        # Scenario A: TWD asset account (C_FF=300k, include_net_worth=True), M=342k, override=280k
        tw_acc = await create_investment_account(
            db,
            InvestmentAccountCreate(
                name="台股證券",
                currency="TWD",
                firefly_account_id="10",
                firefly_account_type="asset",
                included_in_firefly_net_worth=True,
            ),
        )
        await upsert_asset_snapshot(
            db,
            AssetSnapshotUpsert(
                account_id=tw_acc.id,
                snapshot_month="2026-11",
                market_value="342000",
                cost_basis_override="280000",
            ),
        )
        ff_map = {
            "10": {"id": "10", "current_balance": Decimal(300000), "include_net_worth": True},
        }
        vals_a, delta_a, _ = await evaluate_investments_for_month(
            db, [tw_acc], "2026-11", fx_snap, ff_map
        )
        assert vals_a[0].unrealized_pnl == 62000.0  # Display PnL uses override 280k
        assert vals_a[0].net_worth_delta_native == 42000.0  # Net-worth delta deducts C_FF 300k!
        assert delta_a == Decimal(42000)
        assert Decimal(800000) + delta_a == Decimal(842000)

        # Scenario D: Missing month (2026-10 before first snapshot) -> delta MUST be 0 (never -300k!)
        vals_miss, delta_miss, _ = await evaluate_investments_for_month(
            db, [tw_acc], "2026-10", fx_snap, ff_map, sync_live_flags=False
        )
        assert vals_miss[0].snapshot_status == "missing"
        assert vals_miss[0].net_worth_delta_native == 0.0
        assert delta_miss == Decimal(0)

        # Carried-forward month (2026-12 after 2026-11 snapshot)
        vals_cf, delta_cf, _ = await evaluate_investments_for_month(
            db, [tw_acc], "2026-12", fx_snap, ff_map, sync_live_flags=False
        )
        assert vals_cf[0].snapshot_status == "carried_forward"
        assert vals_cf[0].snapshot_month_used == "2026-11"
        assert delta_cf == Decimal(42000)

        # Scenario B: US stock USD account equivalence between include_net_worth=True vs False
        us_acc = await create_investment_account(
            db,
            InvestmentAccountCreate(
                name="美股複委託",
                currency="USD",
                firefly_account_id="20",
                firefly_account_type="asset",
            ),
        )
        await upsert_asset_snapshot(
            db, AssetSnapshotUpsert(account_id=us_acc.id, snapshot_month="2026-11", market_value="12000")
        )
        # Case B1: Firefly include_net_worth=True -> Firefly USD NW = 10,000 USD (320,000 TWD)
        _, delta_b1, _ = await evaluate_investments_for_month(
            db,
            [us_acc],
            "2026-11",
            fx_snap,
            {"20": {"id": "20", "current_balance": Decimal(10000), "include_net_worth": True}},
            sync_live_flags=False,
        )
        total_nw_b1 = Decimal(320000) + delta_b1
        # Case B2: Firefly include_net_worth=False -> Firefly USD NW = 0
        _, delta_b2, _ = await evaluate_investments_for_month(
            db,
            [us_acc],
            "2026-11",
            fx_snap,
            {"20": {"id": "20", "current_balance": Decimal(10000), "include_net_worth": False}},
            sync_live_flags=False,
        )
        total_nw_b2 = Decimal(0) + delta_b2
        assert total_nw_b1 == total_nw_b2 == Decimal(384000)

        # Scenario C: Expense-linked forces included_in_firefly_net_worth=False; currency mismatch raises ValueError / HTTP 400
        exp_acc = await create_investment_account(
            db,
            InvestmentAccountCreate(
                name="券商費用法",
                currency="TWD",
                firefly_account_id="99",
                firefly_account_type="expense",
                included_in_firefly_net_worth=True,
            ),
        )
        assert exp_acc.included_in_firefly_net_worth is False
        assert len(await list_investment_accounts(db)) == 3

    with TestClient(app) as client:
        bad = client.post(
            "/api/v1/finance/investments/accounts",
            json={
                "name": "錯幣別帳戶",
                "currency": "USD",
                "firefly_account_id": "10",
                "firefly_account_type": "asset",
            },
        )
        assert bad.status_code == 400


@pytest.mark.asyncio
async def test_4_monthly_review_legacy_compat_reflection_preservation_and_december_flag(
    isolated_test_env: Path,
) -> None:
    """Legacy monthly_reports rows deserialize cleanly; regeneration preserves reflection_json."""
    await init_db(isolated_test_env)
    legacy_metrics = json.dumps(
        {
            "month": "2026-08",
            "firefly_available": False,
            "financial_stats": [],
            "focus_stats": {
                "total_sessions": 2,
                "total_minutes": 50,
                "completed_schedules_count": 1,
                "completed_todos_count": 3,
                "top_focus_tasks": [],
            },
            "habits_stats": [],
            "overall_habit_pct": 80.0,
        }
    )
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT INTO monthly_reports (report_month, metrics_json, summary_md) VALUES ('2026-08', ?, '# Legacy')",
            (legacy_metrics,),
        )
        await db.commit()

    set_llm_client_override(_MockWorkerLLM("## 溫暖月信\n- 這個月節奏很穩！"))
    with TestClient(app) as client:
        r_old = client.get("/api/v1/reports/monthly/2026-08")
        assert r_old.status_code == 200
        assert r_old.json()["reflection"] is None
        assert r_old.json()["metrics"]["consolidated_finance"] is None

        # Save reflection on 2026-11, then regenerate -> reflection MUST survive!
        r_refl = client.put(
            "/api/v1/reports/monthly/2026-11/reflection",
            json={
                "milestones": ["完成年度設計稿"],
                "stop_habit": "睡前滑手機",
                "strengthen_habit": "每週跑三次",
                "free_note": "調整系統而非自責",
            },
        )
        assert r_refl.status_code == 200
        r_regen = client.post("/api/v1/reports/monthly/2026-11/generate")
        assert r_regen.status_code == 200
        body = r_regen.json()
        assert body["reflection"]["stop_habit"] == "睡前滑手機"
        assert body["reflection"]["milestones"] == ["完成年度設計稿"]
        assert body["is_december_annual_recommended"] is False

        r_dec = client.post("/api/v1/reports/monthly/2026-12/generate")
        assert r_dec.status_code == 200
        assert r_dec.json()["is_december_annual_recommended"] is True


@pytest.mark.asyncio
async def test_5_and_6_annual_review_lifecycle_and_goals_schedule_habit_links(
    isolated_test_env: Path,
) -> None:
    """Test 30-question catalog, annual generation preserving answers, synthesis, export, and goal links."""
    await init_db(isolated_test_env)
    sched_events: list[int] = []
    habit_events: list[int] = []

    async def _on_sched(ev: ScheduleChangedEvent) -> None:
        sched_events.append(ev.item_id)

    async def _on_habit(ev: HabitChangedEvent) -> None:
        habit_events.append(ev.habit_id)

    event_bus.subscribe(ScheduleChangedEvent, _on_sched)
    event_bus.subscribe(HabitChangedEvent, _on_habit)

    ai_json = json.dumps(
        {
            "quarterly_highlights": {"Q1": "穩健起步", "Q2": "", "Q3": "", "Q4": "收尾整理"},
            "dimensions": {
                "work_study": "專注穩步前進",
                "health_energy": "習慣持續累積",
                "relationships": "與摯友保持聯絡",
                "self_investment": "持續投入學習",
            },
            "goals_review": "目標方向清楚",
            "recurring_patterns": ["重視睡眠與專注節奏"],
            "suggested_next_goals": ["每週運動 3 次"],
            "companion_letter": "## 寫給今年的你\n**辛苦了**，你比想像中走得更遠。",
        },
        ensure_ascii=False,
    )
    set_llm_client_override(_MockWorkerLLM(ai_json))

    with TestClient(app) as client:
        cat = client.get("/api/v1/reports/annual/questions")
        assert cat.status_code == 200
        assert cat.json()["total_questions"] == 30
        assert cat.json()["starter_question_ids"] == ["Q01", "Q08", "Q13", "Q22", "Q26", "Q30"]

        # Create 2027 goal and link to schedule + habit
        g_resp = client.post(
            "/api/v1/reports/goals",
            json={
                "target_year": 2027,
                "title": "每週重訓三次",
                "category": "運動與健康",
                "goal_type": "annual_goal",
                "check_in_date": "2027-06-30",
            },
        )
        assert g_resp.status_code == 201
        gid = g_resp.json()["id"]

        ls = client.post(f"/api/v1/reports/goals/{gid}/link-schedule", json={})
        assert ls.status_code == 200
        assert ls.json()["linked_schedule_id"] is not None
        assert len(sched_events) == 1

        lh = client.post(
            f"/api/v1/reports/goals/{gid}/link-habit",
            json={"frequency_type": "weekly", "target_per_week": 3},
        )
        assert lh.status_code == 200
        assert lh.json()["linked_habit_id"] is not None
        assert len(habit_events) == 1

        # Duplicate habit name gracefully returns 409
        lh_dup = client.post(f"/api/v1/reports/goals/{gid}/link-habit", json={})
        assert lh_dup.status_code == 409

        # Generate annual review -> save Q01/Q30 -> regenerate -> verify answers preserved!
        gen1 = client.post("/api/v1/reports/annual/2026/generate", json={})
        assert gen1.status_code == 200
        assert "寫給今年的你" in gen1.json()["companion_letter"]

        ans = client.put(
            "/api/v1/reports/annual/2026/answers",
            json={
                "answers": [
                    {"question_id": "Q01", "answer_md": "關鍵字：穩健、實驗、留白"},
                    {"question_id": "Q30", "answer_md": "2027-06-30 檢視運動習慣"},
                ]
            },
        )
        assert ans.status_code == 200
        assert ans.json()["answered_count"] == 2

        gen2 = client.post("/api/v1/reports/annual/2026/generate", json={"bypass_cache": True})
        assert gen2.status_code == 200
        assert gen2.json()["answers"]["Q01"] == "關鍵字：穩健、實驗、留白"
        assert gen2.json()["answers"]["Q30"] == "2027-06-30 檢視運動習慣"

        set_llm_client_override(_MockWorkerLLM("## 提煉線索\n- 你最重視穩定與身體節奏。"))
        syn = client.post("/api/v1/reports/annual/2026/synthesize", json={})
        assert syn.status_code == 200
        assert "提煉線索" in syn.json()["reflection_synthesis_md"]

        exp = client.get("/api/v1/reports/annual/2026/export")
        assert exp.status_code == 200
        md = exp.json()["markdown"]
        assert "穩健、實驗、留白" in md
        assert "每週重訓三次" in md


@pytest.mark.asyncio
async def test_7_safe_forget_scrub_persona_nulling_and_ast_boundaries(
    isolated_test_env: Path,
) -> None:
    """Safe forget deletes answers/goals & scrubs reflections without deleting report rows; AST matrix holds."""
    await init_db(isolated_test_env)
    secret = "機密火星計畫Z9"
    clear_firefly_report_cache()

    async with get_db_connection(isolated_test_env) as db:
        p2 = await create_persona(db, PersonaCreateRequest(name="TempTwin", content_md="Hi", is_active=False))
        await db.execute(
            """
            INSERT INTO monthly_reports (report_month, metrics_json, summary_md, reflection_json, persona_id)
            VALUES ('2026-10', '{"month":"2026-10","focus_stats":{"total_sessions":0,"total_minutes":0,"completed_schedules_count":0,"completed_todos_count":0}}', '# Oct', ?, ?)
            """,
            (json.dumps({"free_note": f"本月參與{secret}"}, ensure_ascii=False), p2.id),
        )
        cur = await db.execute(
            """
            INSERT INTO annual_reviews (review_year, start_date, end_date, persona_id, reflection_synthesis_md)
            VALUES (2026, '2026-01-01', '2026-12-31', ?, ?)
            """,
            (p2.id, f"提煉提到{secret}"),
        )
        rid = int(cur.lastrowid or 1)
        await db.execute(
            "INSERT INTO annual_review_answers (review_id, question_id, answer_md) VALUES (?, 'Q01', ?)",
            (rid, f"手寫反思包含{secret}"),
        )
        await db.execute(
            "INSERT INTO review_goals (target_year, title, why_note) VALUES (2027, ?, '秘密原因')",
            (f"完成{secret}",),
        )
        await db.commit()

        # Verify delete_persona nulls persona_id cleanly without FK crash
        assert await delete_persona(db, p2.id) is True
        mr_p = await (await db.execute("SELECT persona_id FROM monthly_reports WHERE report_month = '2026-10'")).fetchone()
        ar_p = await (await db.execute("SELECT persona_id FROM annual_reviews WHERE review_year = 2026")).fetchone()
        assert mr_p is not None and mr_p["persona_id"] is None
        assert ar_p is not None and ar_p["persona_id"] is None

        # Safe forget plan -> execute
        plan = await plan_forget_memory(db, secret)
        assert plan["counts"]["annual_answers"] == 1
        assert plan["counts"]["review_goals"] == 1
        assert plan["counts"]["monthly_reflections"] == 1
        assert plan["counts"]["annual_syntheses"] == 1

        res = await execute_forget_plan(db, plan["plan_token"], confirmed=True)
        assert res["status"] == "completed"
        assert res["cleaned_verified"] is True

        # Answers & goals deleted; monthly_reports & annual_reviews rows PRESERVED with text scrubbed!
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM annual_review_answers")).fetchone())["c"]) == 0  # type: ignore[index]
        assert int((await (await db.execute("SELECT COUNT(*) AS c FROM review_goals")).fetchone())["c"]) == 0  # type: ignore[index]
        mr_after = await (await db.execute("SELECT metrics_json, reflection_json FROM monthly_reports WHERE report_month = '2026-10'")).fetchone()
        assert mr_after is not None and "2026-10" in str(mr_after["metrics_json"])
        assert mr_after["reflection_json"] is None
        ar_after = await (await db.execute("SELECT reflection_synthesis_md FROM annual_reviews WHERE review_year = 2026")).fetchone()
        assert ar_after is not None and str(ar_after["reflection_synthesis_md"]) == ""

    # AST dependency matrix & 300-line ceiling verification
    app_dir = WASAT_ROOT / "backend" / "app"

    def _imports(directory: Path) -> set[str]:
        found: set[str] = set()
        for py in directory.rglob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    found.add(node.module)
        return found

    for imp in _imports(app_dir / "finance"):
        if imp.startswith("app."):
            assert imp.startswith(("app.core", "app.finance")), f"Forbidden import in finance/: {imp}"
    for imp in _imports(app_dir / "reports"):
        assert not imp.startswith("app.memory_consolidation"), f"Forbidden import in reports/: {imp}"
    for py in (app_dir / "agent").glob("*.py"):
        assert "memory_consolidation" not in py.read_text(encoding="utf-8"), f"Forbidden string in {py.name}"
    for py in app_dir.rglob("*.py"):
        lines = len(py.read_text(encoding="utf-8").splitlines())
        assert lines <= 300, f"File exceeds 300-line ceiling ({lines}): {py.relative_to(WASAT_ROOT)}"
    assert len((app_dir / "main.py").read_text(encoding="utf-8").splitlines()) < 80
