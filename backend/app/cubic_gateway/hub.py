"""WebSocket Connection Hub, EventBus subscriber, and periodic IDLE clock/schedule sync."""

import asyncio
import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from fastapi import WebSocket

from app.core.config import get_settings
from app.core.database import get_db_connection
from app.core.events import (
    AgentNotificationEvent,
    EventBus,
    HabitLoggedEvent,
    PomodoroUpdatedEvent,
    ProactiveMessageEvent,
    TransactionRecordedEvent,
    UserRepliedEvent,
    event_bus,
)
from app.cubic_gateway.protocol import ServerPong, ServerStateUpdate
from app.cubic_gateway.state_machine import CubicStateMachine


@dataclass
class ConnectedTerminal:
    """Metadata for a connected Cubic WebSocket client."""

    websocket: WebSocket
    client_type: str = "virtual_web"
    device_id: str = "unknown"
    capabilities: list[str] = field(default_factory=lambda: ["display", "keys"])
    connected_at: int = field(default_factory=lambda: int(datetime.now(UTC).timestamp()))


class CubicHub:
    """Multi-connection WebSocket manager bridging EventBus events to /ws/cubic clients."""

    def __init__(self) -> None:
        self.state_machine = CubicStateMachine()
        self._clients: dict[WebSocket, ConnectedTerminal] = {}
        self._subscribed = False
        self._idle_sync_task: asyncio.Task[None] | None = None
        self._last_idle_signature: tuple[str, str, str] | None = None
        self._transient_expires_at: float | None = None

    @property
    def connected_count(self) -> int:
        """Return number of active WebSocket terminal connections."""
        return len(self._clients)

    def list_terminals(self) -> list[dict[str, Any]]:
        """Return serializable metadata for all connected terminals."""
        return [
            {
                "client_type": t.client_type,
                "device_id": t.device_id,
                "capabilities": t.capabilities,
                "connected_at": t.connected_at,
            }
            for t in self._clients.values()
        ]

    async def refresh_idle_context(self) -> bool:
        """Load user timezone and next pending schedule item from SQLite; return True if changed."""
        try:
            async with get_db_connection() as db:
                tz_cur = await db.execute(
                    "SELECT value FROM app_settings WHERE key = 'timezone'"
                )
                tz_row = await tz_cur.fetchone()
                tz_name = str(tz_row["value"]) if tz_row else get_settings().wasat_timezone
                self.state_machine.timezone_name = tz_name

                ev_cur = await db.execute(
                    """
                    SELECT title, start_at, remind_at
                    FROM schedule_items
                    WHERE status = 'pending'
                    ORDER BY COALESCE(start_at, remind_at, created_at) ASC
                    LIMIT 1
                    """
                )
                ev_row = await ev_cur.fetchone()
                if ev_row:
                    ts_str = str(ev_row["start_at"] or ev_row["remind_at"] or "")
                    hm = ts_str[11:16] if len(ts_str) >= 16 else ""
                    prefix = f"{hm} " if hm else ""
                    self.state_machine.next_event_text = f"{prefix}{ev_row['title']}"
                else:
                    self.state_machine.next_event_text = "無即將到來日程"
        except (sqlite3.Error, OSError):
            pass

        idle_payload = self.state_machine.build_idle_payload()
        sig = (
            str(idle_payload.get("time_str", "")),
            str(idle_payload.get("date_str", "")),
            str(idle_payload.get("next_event", "")),
        )
        changed = sig != self._last_idle_signature
        self._last_idle_signature = sig
        return changed

    async def _idle_sync_loop(self, interval_sec: float = 10.0) -> None:
        """Periodically refresh IDLE clock and next_event and broadcast when changed."""
        try:
            while True:
                await asyncio.sleep(interval_sec)
                # Check transient state expiration (auto return to IDLE)
                if self._transient_expires_at is not None and datetime.now(UTC).timestamp() >= self._transient_expires_at:
                    self._transient_expires_at = None
                    if self.state_machine.current_state in ("AGENT_NOTIFY", "FINANCE_POPUP"):
                        await self.broadcast(self.state_machine.to_idle())

                changed = await self.refresh_idle_context()
                if changed and self.state_machine.current_state == "IDLE" and self._clients:
                    await self.broadcast(self.state_machine.get_current_snapshot())
        except asyncio.CancelledError:
            pass

    def start_idle_sync(self, interval_sec: float = 10.0) -> None:
        """Start the background periodic IDLE synchronization task."""
        if self._idle_sync_task is None or self._idle_sync_task.done():
            self._idle_sync_task = asyncio.create_task(self._idle_sync_loop(interval_sec))

    def stop_idle_sync(self) -> None:
        """Stop the background periodic IDLE synchronization task."""
        if self._idle_sync_task and not self._idle_sync_task.done():
            self._idle_sync_task.cancel()
        self._idle_sync_task = None

    async def connect(self, websocket: WebSocket) -> None:
        """Accept a WebSocket connection and send the fresh state snapshot."""
        await websocket.accept()
        self._clients[websocket] = ConnectedTerminal(websocket=websocket)
        # Check transient expiration on new connection
        if self._transient_expires_at is not None and datetime.now(UTC).timestamp() >= self._transient_expires_at:
            self._transient_expires_at = None
            if self.state_machine.current_state in ("AGENT_NOTIFY", "FINANCE_POPUP"):
                self.state_machine.to_idle()

        await self.refresh_idle_context()
        snapshot = self.state_machine.get_current_snapshot()
        await websocket.send_json(snapshot.model_dump())

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a disconnected WebSocket client."""
        self._clients.pop(websocket, None)

    async def broadcast(self, update: ServerStateUpdate) -> None:
        """Push a state_update frame to all connected virtual and hardware terminals."""
        dead_sockets: list[WebSocket] = []
        frame = update.model_dump()
        for ws in list(self._clients):
            try:
                await ws.send_json(frame)
            except (RuntimeError, OSError):
                dead_sockets.append(ws)
        for ws in dead_sockets:
            self.disconnect(ws)

    async def handle_client_message(self, websocket: WebSocket, data: dict[str, Any]) -> None:
        """Dispatch incoming hello, ping, or key_event frames from a terminal."""
        msg_type = str(data.get("type", ""))
        if msg_type == "hello":
            terminal = self._clients.get(websocket)
            if terminal:
                terminal.client_type = str(data.get("client_type", "virtual_web"))
                terminal.device_id = str(data.get("device_id", "web-sim-01"))
                caps = data.get("capabilities")
                if isinstance(caps, list):
                    terminal.capabilities = [str(c) for c in caps]
            await self.refresh_idle_context()
            await websocket.send_json(self.state_machine.get_current_snapshot().model_dump())
        elif msg_type == "ping":
            pong = ServerPong()
            await websocket.send_json(pong.model_dump())
        elif msg_type == "key_event":
            key = str(data.get("key", "HOME")).upper()
            action = str(data.get("action", "SHORT")).upper()
            update = self.state_machine.handle_key(key=key, action=action)
            await self.broadcast(update)

    # --- EventBus Handlers (Zero imports from agent/ or llm/) ---

    async def _on_user_replied(self, _event: UserRepliedEvent) -> None:
        """Clear active notification toast/popup immediately when user replies in any channel."""
        self._transient_expires_at = None
        if self.state_machine.current_state == "AGENT_NOTIFY":
            update = self.state_machine.to_idle()
            await self.broadcast(update)

    async def _on_transaction_recorded(self, event: TransactionRecordedEvent) -> None:
        update = self.state_machine.to_finance_popup(
            title=event.title,
            amount=event.amount,
            category=event.category,
            currency=event.currency,
            today_spent=event.today_spent,
            month_budget=event.month_budget,
            month_remaining=event.month_remaining,
            top_categories=event.top_categories,
            ttl_sec=12,
        )
        self._transient_expires_at = datetime.now(UTC).timestamp() + 12
        await self.broadcast(update)

    async def _on_pomodoro_updated(self, event: PomodoroUpdatedEvent) -> None:
        self._transient_expires_at = None
        update = self.state_machine.to_pomodoro(
            task_title=event.task_title,
            remaining_sec=event.remaining_sec,
            total_sec=event.total_sec,
            progress_pct=event.progress_pct,
            status=event.status,
        )
        await self.broadcast(update)

    async def _on_agent_notification(self, event: AgentNotificationEvent) -> None:
        update = self.state_machine.to_agent_notify(
            title=event.title,
            message=event.message,
            level=event.level,
            avatar_mood=event.avatar_mood,
            ttl_sec=15,
        )
        self._transient_expires_at = datetime.now(UTC).timestamp() + 15
        await self.broadcast(update)

    async def _on_habit_logged(self, event: HabitLoggedEvent) -> None:
        msg = (
            f"{event.habit_name}今日 {event.today_total}/{event.target_per_day}，"
            f"已連續 {event.current_streak} 天！"
        )
        update = self.state_machine.to_agent_notify(
            title="習慣打卡成功",
            message=msg,
            level="info",
            avatar_mood="happy",
            ttl_sec=8,
        )
        self._transient_expires_at = datetime.now(UTC).timestamp() + 8
        await self.broadcast(update)

    async def _on_proactive_message(self, event: ProactiveMessageEvent) -> None:
        update = self.state_machine.to_agent_notify(
            title=event.rule_name,
            message=event.content,
            level="reminder",
            avatar_mood=event.avatar_mood,
            ttl_sec=15,
        )
        self._transient_expires_at = datetime.now(UTC).timestamp() + 15
        await self.broadcast(update)

    def bind_event_bus(self, bus: EventBus | None = None) -> None:
        """Subscribe CubicHub handlers to the core EventBus."""
        target_bus = bus or event_bus
        target_bus.subscribe(UserRepliedEvent, self._on_user_replied)
        target_bus.subscribe(TransactionRecordedEvent, self._on_transaction_recorded)
        target_bus.subscribe(PomodoroUpdatedEvent, self._on_pomodoro_updated)
        target_bus.subscribe(AgentNotificationEvent, self._on_agent_notification)
        target_bus.subscribe(HabitLoggedEvent, self._on_habit_logged)
        target_bus.subscribe(ProactiveMessageEvent, self._on_proactive_message)
        self._subscribed = True


cubic_hub = CubicHub()
