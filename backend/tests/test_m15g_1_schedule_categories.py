"""Milestone 15G-1 tests: smart schedule categorizer, backfill migration, top_titles, AST & .bat checks."""

import ast
from datetime import date
from pathlib import Path

import pytest
import respx
from app.core.database import get_db_connection, init_db
from app.core.migrations import run_migrations
from app.core.schedule_categories import (
    STANDARD_SCHEDULE_CATEGORIES,
    infer_schedule_category,
)
from app.integrations.google.calendar_client import GOOGLE_CALENDAR_API_BASE
from app.integrations.google.oauth_base import GoogleRuntimeConfig
from app.integrations.google.pull_service import pull_google_calendar_incremental
from app.main import app
from fastapi.testclient import TestClient
from httpx import Response

WASAT_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = WASAT_ROOT / "backend" / "app"


def test_infer_schedule_category_rules_and_fallbacks() -> None:
    """Verify keyword classification, explicit override preservation, and 'general' fallback."""
    assert len(STANDARD_SCHEDULE_CATEGORIES) == 7
    assert (
        infer_schedule_category("【GDG on Campus NCKU | 期末聚會 × Matching Day】")
        == "社團與聚會"
    )
    assert infer_schedule_category("健身重訓") == "運動健身"
    assert infer_schedule_category("愛爾蘭留學保單") == "留學與行政"
    assert infer_schedule_category("看《哈利波特》") == "學習與研究"
    assert infer_schedule_category("後端 API 部署 debug") == "工作與開發"
    assert infer_schedule_category("超市買菜整理房間") == "生活與日常"
    assert infer_schedule_category("週末看電影吃披薩") == "休閒娛樂"

    # Unmatched titles stay "general" for full backward compatibility
    assert infer_schedule_category("無意義測試字串 xyz") == "general"
    assert infer_schedule_category("") == "general"

    # Non-generic explicit user/agent categories are never overwritten
    assert infer_schedule_category("健身重訓", "", "留學準備") == "留學準備"
    assert infer_schedule_category("【GDG on Campus NCKU | 期末聚會】", "", "個人專題") == "個人專題"

    # Generic placeholders trigger inference
    assert infer_schedule_category("健身重訓", "", "general") == "運動健身"
    assert infer_schedule_category("健身重訓", "", "未分類") == "運動健身"


@pytest.mark.asyncio
async def test_migration_backfills_general_schedules_idempotently(isolated_test_env: Path) -> None:
    """Verify migration_categorize_general_schedules_v1 runs once and preserves custom categories."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        # Reset migration flag to simulate upgrading an existing database with legacy 'general' rows
        await db.execute(
            "DELETE FROM app_settings WHERE key = 'migration_categorize_general_schedules_v1'"
        )
        await db.executemany(
            """
            INSERT INTO schedule_items (id, kind, title, description, category, status)
            VALUES (?, 'schedule', ?, ?, ?, 'done')
            """,
            [
                (101, "【GDG on Campus NCKU | 期末聚會 × Matching Day】", "", "general"),
                (102, "健身重訓", "練背與深蹲", ""),
                (103, "愛爾蘭留學保單", "", "留學準備"),
                (104, "無意義測試字串 xyz", "", "general"),
            ],
        )
        await db.commit()

        await run_migrations(db)
        await db.commit()

        cur = await db.execute("SELECT id, category FROM schedule_items ORDER BY id ASC")
        rows = {int(r["id"]): str(r["category"]) for r in await cur.fetchall()}
        assert rows[101] == "社團與聚會"
        assert rows[102] == "運動健身"
        assert rows[103] == "留學準備"
        assert rows[104] == "general"

        # Second run must be idempotent (does not overwrite manual edits after flag is set)
        await db.execute("UPDATE schedule_items SET category = 'general' WHERE id = 101")
        await db.commit()
        await run_migrations(db)
        await db.commit()

        cur2 = await db.execute("SELECT category FROM schedule_items WHERE id = 101")
        row101 = await cur2.fetchone()
        assert row101 is not None and str(row101["category"]) == "general"


@pytest.mark.asyncio
@respx.mock
async def test_google_calendar_pull_auto_categorizes_events(isolated_test_env: Path) -> None:
    """Verify Google Calendar pull classifies generic events without LLM calls."""
    await init_db(isolated_test_env)
    cal_url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/primary/events"
    respx.get(cal_url).mock(
        return_value=Response(
            200,
            json={
                "items": [
                    {
                        "id": "gdg_ev_1",
                        "etag": '"e-gdg"',
                        "status": "confirmed",
                        "summary": "【GDG on Campus NCKU | 期末聚會 × Matching Day】",
                        "start": {"dateTime": "2026-12-20T18:00:00+08:00"},
                        "end": {"dateTime": "2026-12-20T20:00:00+08:00"},
                    }
                ]
            },
        )
    )
    cfg = GoogleRuntimeConfig(
        enabled=True,
        bidirectional_enabled=True,
        pull_interval_minutes=10,
        client_id="cid",
        client_secret="csec",
        access_token="tok",
        refresh_token="rtok",
        token_expires_at="2099-01-01T00:00:00",
        account_email="test@example.com",
        sync_calendar=True,
        sync_tasks=False,
        calendar_id="primary",
        tasklist_id="@default",
        calendar_sync_token="",
        tasks_last_pulled_at="",
        last_error="",
        last_synced_at="",
    )

    async with get_db_connection(isolated_test_env) as db:
        pulled = await pull_google_calendar_incremental(db, cfg, "fake_token")
        assert pulled == 1
        cur = await db.execute("SELECT category FROM schedule_items LIMIT 1")
        row = await cur.fetchone()
        assert row is not None and str(row["category"]) == "社團與聚會"


def test_timeline_category_stats_include_sorted_top_titles(isolated_test_env: Path) -> None:
    """Verify GET /api/v1/timeline populates top_titles (up to 3, sorted by duration desc)."""
    today_str = date.today().isoformat()
    with TestClient(app) as client:
        events = [
            ("晨間英文閱讀", f"{today_str}T08:00:00", f"{today_str}T08:30:00"),
            ("論文實驗與分析", f"{today_str}T09:00:00", f"{today_str}T11:00:00"),
            ("看《哈利波特》", f"{today_str}T13:00:00", f"{today_str}T14:30:00"),
            ("自習複習課堂筆記", f"{today_str}T15:00:00", f"{today_str}T15:45:00"),
        ]
        for title, start_at, end_at in events:
            resp = client.post(
                "/api/v1/scheduler/items",
                json={
                    "kind": "schedule",
                    "title": title,
                    "start_at": start_at,
                    "end_at": end_at,
                },
            )
            assert resp.status_code == 201
            assert resp.json()["category"] == "學習與研究"

        tl_resp = client.get(f"/api/v1/timeline?view=day&date={today_str}")
        assert tl_resp.status_code == 200
        stats = tl_resp.json()["category_stats"]
        study_stat = next(s for s in stats if s["category"] == "學習與研究")
        assert study_stat["total_minutes"] == 30 + 120 + 90 + 45
        assert study_stat["top_titles"] == [
            "論文實驗與分析",
            "看《哈利波特》",
            "自習複習課堂筆記",
        ]


def test_ast_module_boundaries_and_agent_isolation() -> None:
    """Verify core/ zero business imports (excl. composition root lifespan.py), scheduler/ core-only, agent/ guard."""
    # schedule_categories.py must be pure standard library (zero app.* imports)
    cat_tree = ast.parse(
        (APP_DIR / "core" / "schedule_categories.py").read_text(encoding="utf-8"),
        filename="schedule_categories.py",
    )
    for node in ast.walk(cat_tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith("app."), f"Forbidden app import {node.module} in schedule_categories.py"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("app."), f"Forbidden app import {alias.name} in schedule_categories.py"

    for py_file in (APP_DIR / "core").glob("*.py"):
        if py_file.name == "lifespan.py":
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app."):
                assert node.module.startswith("app.core"), f"Forbidden import {node.module} in {py_file.name}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("app."):
                        assert alias.name.startswith("app.core"), f"Forbidden import {alias.name} in {py_file.name}"

    for py_file in (APP_DIR / "scheduler").glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app."):
                assert node.module.startswith(("app.core", "app.scheduler")), (
                    f"Forbidden import {node.module} in {py_file.name}"
                )

    for py_file in (APP_DIR / "agent").glob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "memory_consolidation" not in text, f"Forbidden string in {py_file.name}"


def test_windows_batch_launchers_filter_python_processes() -> None:
    """Prevent PowerShell Win32_Process self-match regression in Windows .bat scripts."""
    for rel_path in (
        "start-wasat.bat",
        "stop-wasat.bat",
        "tools/setup-presence-autostart.bat",
    ):
        content = (WASAT_ROOT / rel_path).read_text(encoding="utf-8")
        assert "Win32_Process" in content, f"Missing Win32_Process query in {rel_path}"
        assert "Name LIKE 'python%'" in content, f"Missing python process filter in {rel_path}"
