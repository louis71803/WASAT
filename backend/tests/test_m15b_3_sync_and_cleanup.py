"""Milestone 15B-3 (v0.15.2) tests: EventBus reminder/schedule sync, hydration cleanup, AST boundaries."""

import ast
from pathlib import Path

import pytest
from app.core.database import get_db_connection, init_db
from app.core.events import NotificationAckedEvent, ScheduleChangedEvent, event_bus
from app.notifications.service import (
    acknowledge_notification,
    bind_notification_schedule_sync,
    create_notification,
)
from app.scheduler.schemas import ScheduleItemCreate, ScheduleItemUpdate
from app.scheduler.service import (
    create_schedule_item,
    get_schedule_item,
    update_schedule_item,
)
from app.scheduler.sync_hooks import bind_scheduler_notification_sync

WASAT_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.asyncio
async def test_notification_ack_done_syncs_reminder_schedule_and_emits_google_event(
    isolated_test_env: Path,
) -> None:
    """Acking a reminder notification as done marks the linked schedule done and emits ScheduleChangedEvent once."""
    await init_db(isolated_test_env)
    bind_notification_schedule_sync(event_bus)
    bind_scheduler_notification_sync(event_bus)

    schedule_events: list[ScheduleChangedEvent] = []
    ack_events: list[NotificationAckedEvent] = []

    async def _on_sched(ev: ScheduleChangedEvent) -> None:
        schedule_events.append(ev)

    async def _on_ack(ev: NotificationAckedEvent) -> None:
        ack_events.append(ev)

    event_bus.subscribe(ScheduleChangedEvent, _on_sched)
    event_bus.subscribe(NotificationAckedEvent, _on_ack)

    async with get_db_connection(isolated_test_env) as db:
        item = await create_schedule_item(
            db,
            ScheduleItemCreate(
                kind="reminder",
                title="繳電費",
                remind_at="2026-12-24T10:00:00+08:00",
                status="pending",
            ),
            emit_event=False,
        )
        notif = await create_notification(
            db,
            source_type="reminder",
            source_id=item.id,
            title=item.title,
            message="記得去繳電費喔！",
        )
        acked = await acknowledge_notification(db, notif.id, status="done", channel="discord")
        assert acked is not None and acked.status == "done"

        updated_item = await get_schedule_item(db, item.id)
        assert updated_item is not None
        assert updated_item.status == "done"

    # Exactly 1 ack event and 1 schedule changed event (no loop)
    assert len(ack_events) == 1
    assert ack_events[0].notification_id == notif.id
    assert ack_events[0].source_type == "reminder"
    assert ack_events[0].source_id == item.id
    assert ack_events[0].channel == "discord"

    assert len(schedule_events) == 1
    assert schedule_events[0].item_id == item.id
    assert schedule_events[0].kind == "reminder"
    assert schedule_events[0].status == "done"


@pytest.mark.asyncio
async def test_schedule_done_auto_acks_pending_reminder_notification_without_loop(
    isolated_test_env: Path,
) -> None:
    """Marking a reminder/todo schedule done auto-acks pending reminder notifications with zero loop."""
    await init_db(isolated_test_env)
    bind_notification_schedule_sync(event_bus)
    bind_scheduler_notification_sync(event_bus)

    schedule_events: list[ScheduleChangedEvent] = []
    ack_events: list[NotificationAckedEvent] = []

    async def _on_sched(ev: ScheduleChangedEvent) -> None:
        schedule_events.append(ev)

    async def _on_ack(ev: NotificationAckedEvent) -> None:
        ack_events.append(ev)

    event_bus.subscribe(ScheduleChangedEvent, _on_sched)
    event_bus.subscribe(NotificationAckedEvent, _on_ack)

    async with get_db_connection(isolated_test_env) as db:
        item = await create_schedule_item(
            db,
            ScheduleItemCreate(
                kind="todo",
                title="寄出包裹",
                start_at="2026-12-24T14:00:00+08:00",
                status="pending",
            ),
            emit_event=False,
        )
        notif = await create_notification(
            db,
            source_type="reminder",
            source_id=item.id,
            title=item.title,
            message="別忘了寄包裹～",
        )

        # Dismissing a reminder notification should NOT mark another pending schedule as done
        item_keep = await create_schedule_item(
            db,
            ScheduleItemCreate(kind="reminder", title="預約牙醫", status="pending"),
            emit_event=False,
        )
        notif_dismiss = await create_notification(
            db,
            source_type="reminder",
            source_id=item_keep.id,
            title=item_keep.title,
            message="記得預約牙醫",
        )
        await acknowledge_notification(db, notif_dismiss.id, status="dismissed", channel="web")
        still_pending = await get_schedule_item(db, item_keep.id)
        assert still_pending is not None and still_pending.status == "pending"

        # Reset spies before testing reverse schedule -> notification sync
        schedule_events.clear()
        ack_events.clear()

        updated = await update_schedule_item(
            db,
            item.id,
            ScheduleItemUpdate(status="done"),
            emit_event=True,
        )
        assert updated is not None and updated.status == "done"

        notif_row = await (
            await db.execute("SELECT status, ack_channel FROM notifications WHERE id = ?", (notif.id,))
        ).fetchone()
        assert notif_row is not None
        assert str(notif_row["status"]) == "done"
        assert str(notif_row["ack_channel"]) == "web"

    assert len(schedule_events) == 1
    assert schedule_events[0].item_id == item.id
    assert schedule_events[0].status == "done"
    assert len(ack_events) == 1
    assert ack_events[0].notification_id == notif.id
    assert ack_events[0].status == "done"
    assert ack_events[0].channel == "web"


@pytest.mark.asyncio
async def test_default_rules_no_hydration_and_idempotent_onetime_migration(
    isolated_test_env: Path,
) -> None:
    """Fresh DB seeds 3 rules (no 90m hydration); legacy DB cleans default rule once while preserving custom rules."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        rows = await (await db.execute("SELECT name, rule_type, interval_minutes FROM proactive_rules")).fetchall()
        assert len(rows) == 3
        assert all(str(r["rule_type"]) != "hydration" for r in rows)
        mig_row = await (
            await db.execute(
                "SELECT value FROM app_settings WHERE key = 'migration_removed_default_hydration_rule'"
            )
        ).fetchone()
        assert mig_row is not None and str(mig_row["value"]) == "1"

        # Simulate legacy DB prior to migration with default 90m hydration + custom user rules
        await db.execute("DELETE FROM app_settings WHERE key = 'migration_removed_default_hydration_rule'")
        await db.execute(
            """
            INSERT INTO proactive_rules (name, rule_type, trigger_type, interval_minutes, enabled, desk_only)
            VALUES
              ('喝水與伸展提醒', 'hydration', 'interval', 90, 0, 1),
              ('自訂喝水提醒', 'hydration', 'interval', 45, 1, 1),
              ('晚間散步提醒', 'custom', 'daily', NULL, 1, 0)
            """
        )
        await db.commit()

    # Re-run init_db -> removes default 90m rule once, preserves custom rules
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        names = {
            str(r["name"])
            for r in await (await db.execute("SELECT name FROM proactive_rules")).fetchall()
        }
        assert "喝水與伸展提醒" not in names
        assert "自訂喝水提醒" in names
        assert "晚間散步提醒" in names
        assert len(names) == 5

        # If the user manually re-creates a 90m hydration rule later, future restarts must NOT delete it
        await db.execute(
            """
            INSERT INTO proactive_rules (name, rule_type, trigger_type, interval_minutes, enabled, desk_only)
            VALUES ('喝水與伸展提醒', 'hydration', 'interval', 90, 1, 1)
            """
        )
        await db.commit()

    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        names_after = {
            str(r["name"])
            for r in await (await db.execute("SELECT name FROM proactive_rules")).fetchall()
        }
        assert "喝水與伸展提醒" in names_after


def test_scheduler_and_notifications_ast_boundaries_and_bat_launchers() -> None:
    """Verify strict AST module isolation between scheduler/ and notifications/, plus valid .bat launchers."""

    def _internal_imports(directory: Path) -> set[str]:
        found: set[str] = set()
        for py_file in directory.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(a.name for a in node.names if a.name.startswith("app."))
                elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app."):
                    found.add(node.module)
        return found

    sched_imports = _internal_imports(WASAT_ROOT / "backend" / "app" / "scheduler")
    notif_imports = _internal_imports(WASAT_ROOT / "backend" / "app" / "notifications")

    assert all(m.startswith(("app.core", "app.scheduler")) for m in sched_imports), sched_imports
    assert all(m.startswith(("app.core", "app.notifications")) for m in notif_imports), notif_imports
    assert not any(m.startswith("app.notifications") for m in sched_imports)
    assert not any(m.startswith("app.scheduler") for m in notif_imports)

    for rel in ("start-wasat.bat", "stop-wasat.bat", "tools/setup-presence-autostart.bat"):
        bat_path = WASAT_ROOT / rel
        assert bat_path.is_file(), f"Missing launcher: {rel}"
        content = bat_path.read_text(encoding="utf-8")
        assert "@echo off" in content
        assert "chcp 65001" in content
        assert "%~dp0" in content
        assert "C:\\Users\\" not in content
