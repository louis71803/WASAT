"""Milestone 13C automated tests: BUG-012/013, presence_agent, break engine, and Cubic 5th state."""

import ast
import importlib.util
import sys
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Self

import aiosqlite
import pytest
from app.agent.bubbles import split_into_bubbles
from app.agent.history import load_history_messages
from app.core.database import init_db
from app.core.events import EventBus
from app.cubic_gateway.hub import CubicHub
from app.finance.drafts import create_transaction_draft, list_transaction_drafts
from app.finance.schemas import (
    AssetAccountOption,
    CurrencyOption,
    FinanceOptionsResponse,
    TransactionDraftCreateRequest,
)
from app.presence.config import update_break_config
from app.presence.engine import PresenceBreakEngine
from app.presence.schemas import BreakConfigUpdate, PresenceHeartbeatRequest
from app.scheduler.pomodoro import pomodoro_manager
from app.scheduler.schemas import PomodoroStatusResponse

WASAT_ROOT = Path(__file__).resolve().parents[2]


def _load_presence_agent_module() -> ModuleType:
    script_path = WASAT_ROOT / "tools" / "presence_agent.py"
    spec = importlib.util.spec_from_file_location("presence_agent", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


async def _make_memory_db(tmp_path: Path) -> aiosqlite.Connection:
    db_path = tmp_path / "test_m13c.db"
    await init_db(db_path)
    conn = await aiosqlite.connect(db_path)
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@pytest.mark.asyncio
async def test_bug012_drafts_skip_archived_expired_and_cancel_superseded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = await _make_memory_db(tmp_path)
    try:
        mock_opts = FinanceOptionsResponse(
            accounts=[AssetAccountOption(id="1", name="Cash", currency_code="TWD")],
            currencies=[CurrencyOption(code="TWD", name="New Taiwan Dollar", symbol="NT$")],
            categories=["餐飲"],
            tags=[],
        )

        async def _fake_opts(_conn: aiosqlite.Connection) -> FinanceOptionsResponse:
            return mock_opts

        monkeypatch.setattr("app.finance.drafts.get_finance_options", _fake_opts)

        # Create active and archived conversations
        cur1 = await db.execute("INSERT INTO conversations (title, channel, is_archived) VALUES ('Active', 'main', 0)")
        active_cid = int(cur1.lastrowid or 1)
        cur2 = await db.execute("INSERT INTO conversations (title, channel, is_archived) VALUES ('Old', 'main', 1)")
        archived_cid = int(cur2.lastrowid or 2)
        await db.commit()

        # Draft in archived conversation should be ignored in pending list
        await create_transaction_draft(
            db,
            TransactionDraftCreateRequest(
                conversation_id=archived_cid, title="舊帳", amount=100, source_name="Cash", category="餐飲"
            ),
        )
        # Stale (>24h) draft in active conversation should be ignored
        stale = await create_transaction_draft(
            db,
            TransactionDraftCreateRequest(
                conversation_id=active_cid, title="過期帳", amount=120, source_name="Cash", category="餐飲"
            ),
        )
        old_ts = (datetime.now(UTC) - timedelta(hours=30)).strftime("%Y-%m-%d %H:%M:%S")
        await db.execute("UPDATE transaction_drafts SET created_at = ? WHERE id = ?", (old_ts, stale.id))
        await db.commit()

        # Invalid draft + duplicate draft in active conversation should both be auto-cancelled when new one arrives
        invalid = await create_transaction_draft(
            db,
            TransactionDraftCreateRequest(
                conversation_id=active_cid, title="錯帳", amount=50, source_name="NoSuchWallet", category="餐飲"
            ),
        )
        assert not invalid.is_valid
        dup_first = await create_transaction_draft(
            db,
            TransactionDraftCreateRequest(
                conversation_id=active_cid, title="午餐拉麵", amount=250, source_name="Cash", category="餐飲"
            ),
        )
        dup_second = await create_transaction_draft(
            db,
            TransactionDraftCreateRequest(
                conversation_id=active_cid, title="午餐拉麵", amount=250, source_name="Cash", category="餐飲"
            ),
        )

        pending = await list_transaction_drafts(db, status_filter="pending")
        assert [d.id for d in pending] == [dup_second.id]

        # Confirm previous invalid and duplicate drafts were marked cancelled
        rows = await (
            await db.execute(
                "SELECT id, status FROM transaction_drafts WHERE id IN (?, ?)", (invalid.id, dup_first.id)
            )
        ).fetchall()
        statuses = {int(r["id"]): str(r["status"]) for r in rows}
        assert statuses[invalid.id] == "cancelled"
        assert statuses[dup_first.id] == "cancelled"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_bug013_bubble_fallback_and_history_preservation(tmp_path: Path) -> None:
    # 1. Paragraph fallback splits conversational paragraphs while protecting code fences & lists
    reply = (
        "你今天又喝手搖飲囉哈哈\n\n"
        "記帳明細如下：\n\n"
        "- 品項：珍奶 65 元\n"
        "- 分類：餐飲\n\n"
        "```python\nx = 1\n\ny = 2\n```\n\n"
        "記得多喝白開水喔！"
    )
    bubbles = split_into_bubbles(reply, enabled=True, max_bubbles=5)
    assert len(bubbles) == 3
    assert bubbles[0] == "你今天又喝手搖飲囉哈哈"
    assert "```python\nx = 1\n\ny = 2\n```" in bubbles[1]
    assert "- 品項：珍奶 65 元" in bubbles[1]
    assert bubbles[2] == "記得多喝白開水喔！"

    # Table protection check
    table_reply = "整理給你：\n\n| 項目 | 金額 |\n| --- | --- |\n| 午餐 | 120 |\n\n吃飽再繼續加油！"
    t_bubbles = split_into_bubbles(table_reply, enabled=True)
    assert len(t_bubbles) == 2
    assert "| 午餐 | 120 |" in t_bubbles[0]
    assert t_bubbles[1] == "吃飽再繼續加油！"

    # 2. history.py keeps ||| on latest 3 assistant messages when bubble split is enabled
    db = await _make_memory_db(tmp_path)
    try:
        cur = await db.execute("INSERT INTO conversations (title, channel) VALUES ('Bubbles', 'main')")
        cid = int(cur.lastrowid or 1)
        for idx in range(1, 6):
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
                (cid, f"msg {idx}"),
            )
            await db.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', ?)",
                (cid, f"partA-{idx} ||| partB-{idx}"),
            )
        await db.commit()

        hist = await load_history_messages(db, cid)
        asst_msgs = [m["content"] for m in hist if m["role"] == "assistant"]
        assert len(asst_msgs) == 5
        assert "|||" not in asst_msgs[0]
        assert "|||" not in asst_msgs[1]
        assert "|||" in asst_msgs[2]
        assert "|||" in asst_msgs[3]
        assert "|||" in asst_msgs[4]

        # When disabled, all assistant messages restore ||| to newlines
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('chat_bubble_split_enabled', 'false', 0)"
        )
        await db.commit()
        hist_off = await load_history_messages(db, cid)
        asst_off = [m["content"] for m in hist_off if m["role"] == "assistant"]
        assert all("|||" not in msg for msg in asst_off)
    finally:
        await db.close()


def test_presence_agent_cross_platform_parsers() -> None:
    mod = _load_presence_agent_module()
    mac_sample = '''
    +-o IOHIDSystem  <class IOHIDSystem, id 0x1000003>
      {
        "HIDIdleTime" = 125400000000
      }
    '''
    assert mod.parse_macos_ioreg_idle(mac_sample) == 125
    assert mod.parse_macos_ioreg_idle("no idle time") is None
    assert mod.parse_xprintidle_output("45200\n") == 45
    assert mod.parse_xprintidle_output("invalid") is None

    payload = mod.build_heartbeat_payload(
        device_id="win-workstation", os_type="Windows", idle_sec=12, is_fullscreen=True
    )
    assert payload == {
        "device_id": "win-workstation",
        "os_type": "windows",
        "idle_sec": 12,
        "is_fullscreen": True,
        "source": "host_agent",
    }


@pytest.mark.asyncio
async def test_presence_break_engine_lifecycle_guards_and_cubic_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = await _make_memory_db(tmp_path)
    try:
        bus = EventBus()
        hub = CubicHub()
        hub.bind_event_bus(bus)

        @asynccontextmanager
        async def _db_ctx():
            yield db

        engine = PresenceBreakEngine()
        engine.bind_event_bus(bus, db_factory=_db_ctx)
        await update_break_config(db, BreakConfigUpdate(break_engine_enabled=True, presence_host_enabled=True))

        # 1. Continuous 20-min presence triggers micro break -> notification + Cubic BREAK_COMPANION
        t0 = datetime.now(UTC) + timedelta(minutes=10)
        hb_active = PresenceHeartbeatRequest(device_id="pc", os_type="windows", idle_sec=2, is_fullscreen=False)
        engine.record_heartbeat(hb_active, now_utc=t0)
        await engine.tick(db, now_utc=t0)

        t_20m = t0 + timedelta(minutes=20)
        engine.record_heartbeat(hb_active, now_utc=t_20m)
        await engine.tick(db, now_utc=t_20m)
        await engine.wait_pending_events()

        assert engine.active_break is not None
        assert engine.active_break.break_type == "micro"
        assert hub.state_machine.current_state == "BREAK_COMPANION"
        notif_id = engine.active_break.notification_id
        assert notif_id is not None

        row = await (await db.execute("SELECT source_type, status FROM notifications WHERE id = ?", (notif_id,))).fetchone()
        assert row is not None and row["source_type"] == "break" and row["status"] == "pending"

        # 2. Cubic HOME key -> done -> updates notification to 'done' and returns Cubic to IDLE
        await hub.handle_key_event("HOME", "SHORT")
        assert engine.active_break is None
        assert hub.state_machine.current_state == "IDLE"
        row_done = await (await db.execute("SELECT status, ack_channel FROM notifications WHERE id = ?", (notif_id,))).fetchone()
        assert row_done["status"] == "done" and row_done["ack_channel"] == "cubic"

        # 3. Away >= 300s resets sedentary timers
        engine.continuous_active_sec = 900.0
        engine.since_last_micro_sec = 900.0
        engine.since_last_long_sec = 900.0
        t_away1 = t_20m + timedelta(seconds=120)
        await engine.tick(db, now_utc=t_away1)
        t_away2 = t_away1 + timedelta(seconds=310)
        await engine.tick(db, now_utc=t_away2)
        assert engine.continuous_active_sec == 0.0
        assert engine.since_last_long_sec == 0.0

        # 4. Health-first fullscreen guard: False allows break, True pauses
        t_fs0 = t_away2 + timedelta(seconds=10)
        hb_fs = PresenceHeartbeatRequest(device_id="pc", os_type="windows", idle_sec=1, is_fullscreen=True)
        engine.record_heartbeat(hb_fs, now_utc=t_fs0)
        await engine.tick(db, now_utc=t_fs0)
        t_fs20 = t_fs0 + timedelta(minutes=20)
        engine.record_heartbeat(hb_fs, now_utc=t_fs20)
        await engine.tick(db, now_utc=t_fs20)
        await engine.wait_pending_events()
        assert engine.active_break is not None  # default pause_during_fullscreen=False -> triggers!

        # Cubic RIGHT key -> snooze (keeps notification pending, returns Cubic to IDLE)
        snooze_nid = engine.active_break.notification_id
        await hub.handle_key_event("RIGHT", "SHORT")
        assert engine.active_break is None
        assert hub.state_machine.current_state == "IDLE"
        row_snz = await (await db.execute("SELECT status FROM notifications WHERE id = ?", (snooze_nid,))).fetchone()
        assert row_snz["status"] == "pending"

        # Now enable pause_during_fullscreen=True and advance past snooze
        await update_break_config(db, BreakConfigUpdate(break_pause_during_fullscreen=True))
        t_fs26 = t_fs20 + timedelta(minutes=6)
        engine.record_heartbeat(hb_fs, now_utc=t_fs26)
        await engine.tick(db, now_utc=t_fs26)
        assert engine.active_break is None
        assert engine.paused_reason == "fullscreen"

        # 5. Pomodoro guard: False allows break, True pauses
        await update_break_config(
            db, BreakConfigUpdate(break_pause_during_fullscreen=False, break_pause_during_pomodoro=True)
        )
        monkeypatch.setattr(
            pomodoro_manager,
            "get_status",
            lambda: PomodoroStatusResponse(
                session_id=1,
                task_title="Focus",
                duration_sec=1500,
                elapsed_sec=900,
                remaining_sec=600,
                progress_pct=60,
                status="running",
            ),
        )
        t_pomo = t_fs26 + timedelta(seconds=10)
        engine.record_heartbeat(hb_active, now_utc=t_pomo)
        await engine.tick(db, now_utc=t_pomo)
        assert engine.active_break is None
        assert engine.paused_reason == "pomodoro"

        # Disable pause_during_pomodoro -> triggers even while Pomodoro runs, then LEFT -> skip
        await update_break_config(db, BreakConfigUpdate(break_pause_during_pomodoro=False))
        t_pomo2 = t_pomo + timedelta(seconds=10)
        engine.record_heartbeat(hb_active, now_utc=t_pomo2)
        await engine.tick(db, now_utc=t_pomo2)
        await engine.wait_pending_events()
        assert engine.active_break is not None
        skip_nid = engine.active_break.notification_id
        await hub.handle_key_event("LEFT", "SHORT")
        assert engine.active_break is None
        assert hub.state_machine.current_state == "IDLE"
        row_skip = await (await db.execute("SELECT status FROM notifications WHERE id = ?", (skip_nid,))).fetchone()
        assert row_skip["status"] == "dismissed"

        # 6. Away schedule guard (default True)
        t_sched = t_pomo2 + timedelta(minutes=21)
        await db.execute(
            """
            INSERT INTO schedule_items (kind, title, start_at, end_at, status)
            VALUES ('schedule', '去公園打羽球', ?, ?, 'pending')
            """,
            (
                (t_sched - timedelta(minutes=10)).isoformat(),
                (t_sched + timedelta(minutes=50)).isoformat(),
            ),
        )
        await db.commit()
        engine.since_last_micro_sec = 1300.0
        engine.record_heartbeat(hb_active, now_utc=t_sched)
        await engine.tick(db, now_utc=t_sched)
        assert engine.active_break is None
        assert engine.paused_reason == "away_schedule"
    finally:
        await db.close()


def test_module_dependency_matrix_for_presence_and_cubic() -> None:
    """Verify cubic_gateway/ never imports presence/ and presence/ never imports agent/ or cubic_gateway/."""
    def _imports_in_dir(directory: Path) -> set[str]:
        found: set[str] = set()
        for py_file in directory.glob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    found.add(node.module)
        return found

    cubic_imports = _imports_in_dir(WASAT_ROOT / "backend" / "app" / "cubic_gateway")
    presence_imports = _imports_in_dir(WASAT_ROOT / "backend" / "app" / "presence")

    assert not any(imp.startswith("app.presence") for imp in cubic_imports)
    assert not any(imp.startswith(("app.agent", "app.cubic_gateway", "app.llm", "app.proactive")) for imp in presence_imports)


@pytest.mark.asyncio
async def test_bug017_dual_slot_host_priority_and_fallback(tmp_path: Path) -> None:
    """BUG-017: browser heartbeats never overwrite fresh host_agent; fallback occurs only after 60s."""
    db = await _make_memory_db(tmp_path)
    try:
        engine = PresenceBreakEngine()
        await update_break_config(db, BreakConfigUpdate(break_engine_enabled=True, presence_host_enabled=False))

        t0 = datetime(2026, 12, 17, 11, 0, 0, tzinfo=UTC)
        hb_host = PresenceHeartbeatRequest(
            device_id="win-pc", os_type="windows", idle_sec=3, is_fullscreen=False, source="host_agent"
        )
        hb_browser = PresenceHeartbeatRequest(
            device_id="web-browser", os_type="browser", idle_sec=0, is_fullscreen=False, source="browser"
        )

        # Even before presence_host_enabled=True is toggled, host heartbeat is tracked & surfaced
        engine.record_heartbeat(hb_host, now_utc=t0)
        engine.record_heartbeat(hb_browser, now_utc=t0 + timedelta(seconds=10))
        engine.record_heartbeat(hb_browser, now_utc=t0 + timedelta(seconds=40))

        st_45 = await engine.get_status(db, now_utc=t0 + timedelta(seconds=45))
        assert st_45.source == "host_agent"
        assert st_45.host_connected is True
        assert st_45.os_type == "windows"
        assert st_45.device_id == "win-pc"

        # Enable host toggle via config -> apply_config refreshes without losing host slot
        cfg_on = await update_break_config(db, BreakConfigUpdate(presence_host_enabled=True))
        engine.apply_config(cfg_on, now_utc=t0 + timedelta(seconds=46))
        st_50 = await engine.get_status(db, now_utc=t0 + timedelta(seconds=50))
        assert st_50.source == "host_agent"
        assert st_50.host_connected is True

        # After > 60s without host_agent heartbeat, smoothly fall back to fresh browser heartbeat
        engine.record_heartbeat(hb_browser, now_utc=t0 + timedelta(seconds=62))
        st_65 = await engine.get_status(db, now_utc=t0 + timedelta(seconds=65))
        assert st_65.source == "browser"
        assert st_65.host_connected is False
        assert st_65.os_type == "browser"
    finally:
        await db.close()


def test_bug017_win32_tick_wraparound_send_heartbeat_and_pythonw(monkeypatch: pytest.MonkeyPatch) -> None:
    """BUG-017: verify 32-bit unsigned wrap-around math, send_heartbeat bool results, and pythonw stdout=None."""
    import io
    import urllib.error
    import urllib.request

    mod = _load_presence_agent_module()

    # 32-bit unsigned wrap-around: (0x00001200 - 0xFFFFFF00) & 0xFFFFFFFF = 0x1300 = 4864ms -> 4s
    assert mod.compute_win32_idle_sec(0x00001200, 0xFFFFFF00) == 4
    assert mod.compute_win32_idle_sec(15500, 10000) == 5
    assert mod.DEFAULT_BASE_URL == "http://127.0.0.1:3000"

    # Clamp oversized idle_sec so backend Pydantic (le=86400) never returns HTTP 422
    clamped = mod.build_heartbeat_payload(device_id="pc", os_type="windows", idle_sec=999999, is_fullscreen=False)
    assert clamped["idle_sec"] == 86400

    # Safe logging when running under pythonw.exe (sys.stdout is None)
    monkeypatch.setattr(mod.sys, "stdout", None)
    mod._log("[OK] should not raise under pythonw")

    class _FakeResp:
        def __init__(self, status: int) -> None:
            self.status = status

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    payload = mod.build_heartbeat_payload(device_id="pc", os_type="windows", idle_sec=2, is_fullscreen=False)

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=5.0: _FakeResp(200))
    assert mod.send_heartbeat("http://127.0.0.1:3000", payload) is True

    def _raise_http_422(req: object, timeout: float = 5.0) -> object:
        raise urllib.error.HTTPError(
            "http://127.0.0.1:3000/api/v1/presence/heartbeat", 422, "Unprocessable", {}, io.BytesIO(b"bad payload")
        )

    monkeypatch.setattr(urllib.request, "urlopen", _raise_http_422)
    assert mod.send_heartbeat("http://127.0.0.1:3000", payload) is False

    def _raise_conn_refused(req: object, timeout: float = 5.0) -> object:
        raise urllib.error.URLError("Connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", _raise_conn_refused)
    assert mod.send_heartbeat("http://127.0.0.1:3000", payload) is False


@pytest.mark.asyncio
async def test_bug016_get_status_advances_wall_clock_between_ticks(tmp_path: Path) -> None:
    """BUG-016: get_status() returns real-time elapsed active seconds and decremented countdowns."""
    db = await _make_memory_db(tmp_path)
    try:
        engine = PresenceBreakEngine()
        await update_break_config(db, BreakConfigUpdate(break_engine_enabled=True, presence_host_enabled=True))

        t0 = datetime(2026, 12, 17, 12, 0, 0, tzinfo=UTC)
        hb = PresenceHeartbeatRequest(device_id="pc", os_type="windows", idle_sec=1, is_fullscreen=False)
        engine.record_heartbeat(hb, now_utc=t0)
        await engine.tick(db, now_utc=t0)

        st0 = await engine.get_status(db, now_utc=t0)
        assert st0.continuous_active_sec == 0
        assert st0.next_micro_in_sec == 1200
        assert st0.next_long_in_sec == 3600

        # 17 seconds later (no tick yet): get_status() must reflect live wall-clock progress
        st1 = await engine.get_status(db, now_utc=t0 + timedelta(seconds=17))
        assert st1.continuous_active_sec == 17
        assert st1.next_micro_in_sec == 1183
        assert st1.next_long_in_sec == 3583

        # Disabling break engine clears countdowns cleanly via apply_config
        cfg_off = await update_break_config(db, BreakConfigUpdate(break_engine_enabled=False))
        engine.apply_config(cfg_off, now_utc=t0 + timedelta(seconds=20))
        st_off = await engine.get_status(db, now_utc=t0 + timedelta(seconds=25))
        assert st_off.next_micro_in_sec is None
        assert st_off.next_long_in_sec is None
    finally:
        await db.close()
