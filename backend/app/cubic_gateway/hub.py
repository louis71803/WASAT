"""WebSocket Connection Hub, EventBus subscriber, and periodic IDLE clock/schedule sync."""

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from fastapi import WebSocket

from app.core.events import (
    AgentNotificationEvent,
    BreakActionRequestedEvent,
    BreakEndedEvent,
    BreakTriggeredEvent,
    BreakUpdatedEvent,
    EventBus,
    HabitLoggedEvent,
    NotificationAckedEvent,
    PomodoroUpdatedEvent,
    ProactiveMessageEvent,
    TransactionRecordedEvent,
    UserRepliedEvent,
    event_bus,
)
from app.cubic_gateway.idle_context import fetch_idle_context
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
        self._bus: EventBus = event_bus
        self._clients: dict[WebSocket, ConnectedTerminal] = {}
        self._subscribed = False
        self._idle_sync_task: asyncio.Task[None] | None = None
        self._last_idle_signature: tuple[str, str, str, int] | None = None
        self._transient_expires_at: float | None = None

    @property
    def connected_count(self) -> int:
        return len(self._clients)

    def list_terminals(self) -> list[dict[str, Any]]:
        return [
            {
                "client_type": t.client_type,
                "device_id": t.device_id,
                "capabilities": t.capabilities,
                "connected_at": t.connected_at,
            }
            for t in self._clients.values()
        ]

    async def refresh_idle_context(self, now_utc: datetime | None = None) -> bool:
        """Load timezone, next upcoming schedule, and pending notification count from SQLite."""
        ctx = await fetch_idle_context(now_utc=now_utc)
        if ctx is not None:
            tz_name, next_event_text, unread_count = ctx
            self.state_machine.timezone_name = tz_name
            self.state_machine.next_event_text = next_event_text
            self.state_machine.unread_count = unread_count

        idle_payload = self.state_machine.build_idle_payload()
        sig = (
            str(idle_payload.get("time_str", "")),
            str(idle_payload.get("date_str", "")),
            str(idle_payload.get("next_event", "")),
            int(idle_payload.get("unread_count", 0)),
        )
        changed = sig != self._last_idle_signature
        self._last_idle_signature = sig
        return changed

    async def _idle_sync_loop(self, interval_sec: float = 10.0) -> None:
        try:
            while True:
                await asyncio.sleep(interval_sec)
                if self._transient_expires_at is not None and datetime.now(UTC).timestamp() >= self._transient_expires_at:
                    self._transient_expires_at = None
                    if self.state_machine.current_state in ("AGENT_NOTIFY", "FINANCE_POPUP"):
                        await self.refresh_idle_context()
                        await self.broadcast(self.state_machine.to_idle())
                        continue

                changed = await self.refresh_idle_context()
                if changed and self.state_machine.current_state == "IDLE" and self._clients:
                    await self.broadcast(self.state_machine.get_current_snapshot())
        except asyncio.CancelledError:
            pass

    def start_idle_sync(self, interval_sec: float = 10.0) -> None:
        if self._idle_sync_task is None or self._idle_sync_task.done():
            self._idle_sync_task = asyncio.create_task(self._idle_sync_loop(interval_sec))

    def stop_idle_sync(self) -> None:
        if self._idle_sync_task and not self._idle_sync_task.done():
            self._idle_sync_task.cancel()
        self._idle_sync_task = None

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._clients[websocket] = ConnectedTerminal(websocket=websocket)
        if self._transient_expires_at is not None and datetime.now(UTC).timestamp() >= self._transient_expires_at:
            self._transient_expires_at = None
            if self.state_machine.current_state in ("AGENT_NOTIFY", "FINANCE_POPUP"):
                self.state_machine.to_idle()

        await self.refresh_idle_context()
        await websocket.send_json(self.state_machine.get_current_snapshot().model_dump())

    def disconnect(self, websocket: WebSocket) -> None:
        self._clients.pop(websocket, None)

    async def broadcast(self, update: ServerStateUpdate) -> None:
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
            await websocket.send_json(ServerPong().model_dump())
        elif msg_type == "key_event":
            key = str(data.get("key", "HOME")).upper()
            action = str(data.get("action", "SHORT")).upper()
            await self.handle_key_event(key=key, action=action)

    async def handle_key_event(self, key: str, action: str = "SHORT") -> None:
        """Handle terminal key presses, routing BREAK_COMPANION keys via EventBus."""
        if self.state_machine.current_state == "BREAK_COMPANION" and action == "SHORT":
            key_to_action = {"HOME": "done", "RIGHT": "snooze", "LEFT": "skip"}
            mapped = key_to_action.get(key)
            if mapped:
                brk_id = str(self.state_machine.last_break_payload.get("break_id", "")) or None
                await self._bus.publish(
                    BreakActionRequestedEvent(action=mapped, channel="cubic", break_id=brk_id)
                )
                return
        await self.broadcast(self.state_machine.handle_key(key=key, action=action))

    # --- EventBus Handlers (Zero imports from business modules) ---

    async def _on_user_replied(self, _event: UserRepliedEvent) -> None:
        self._transient_expires_at = None
        if self.state_machine.current_state == "AGENT_NOTIFY":
            await self.refresh_idle_context()
            await self.broadcast(self.state_machine.to_idle())

    async def _on_notification_acked(self, _event: NotificationAckedEvent) -> None:
        self._transient_expires_at = None
        await self.refresh_idle_context()
        if self.state_machine.current_state in ("AGENT_NOTIFY", "IDLE"):
            await self.broadcast(self.state_machine.to_idle())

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
            title=event.title, message=event.message, level=event.level, avatar_mood=event.avatar_mood, ttl_sec=15
        )
        self._transient_expires_at = datetime.now(UTC).timestamp() + 15
        await self.broadcast(update)

    async def _on_habit_logged(self, event: HabitLoggedEvent) -> None:
        msg = f"{event.habit_name}今日 {event.today_total}/{event.target_per_day}，已連續 {event.current_streak} 天！"
        update = self.state_machine.to_agent_notify(
            title="習慣打卡成功", message=msg, level="info", avatar_mood="happy", ttl_sec=8
        )
        self._transient_expires_at = datetime.now(UTC).timestamp() + 8
        await self.broadcast(update)

    async def _on_proactive_message(self, event: ProactiveMessageEvent) -> None:
        if (
            self.state_machine.current_state == "BREAK_COMPANION"
            and event.rule_id == 0
            and event.notification_id == self.state_machine.last_break_payload.get("notification_id")
        ):
            return
        await self.refresh_idle_context()
        update = self.state_machine.to_agent_notify(
            title=event.rule_name,
            message=event.content,
            level="reminder",
            avatar_mood=event.avatar_mood,
            ttl_sec=15,
            notification_id=event.notification_id,
        )
        self._transient_expires_at = datetime.now(UTC).timestamp() + 15
        await self.broadcast(update)

    async def _on_break_triggered(self, event: BreakTriggeredEvent) -> None:
        self._transient_expires_at = None
        update = self.state_machine.to_break_companion(
            break_id=event.break_id,
            notification_id=event.notification_id,
            break_type=event.break_type,
            title=event.title,
            suggestion=event.suggestion,
            duration_sec=event.duration_sec,
            remaining_sec=event.duration_sec,
            progress_pct=0,
            avatar_action=event.avatar_action,
        )
        await self.broadcast(update)

    async def _on_break_updated(self, event: BreakUpdatedEvent) -> None:
        self._transient_expires_at = None
        update = self.state_machine.to_break_companion(
            break_id=event.break_id,
            notification_id=event.notification_id,
            break_type=event.break_type,
            title=event.title,
            suggestion=event.suggestion,
            duration_sec=event.duration_sec,
            remaining_sec=event.remaining_sec,
            progress_pct=event.progress_pct,
            avatar_action=event.avatar_action,
        )
        await self.broadcast(update)

    async def _on_break_ended(self, _event: BreakEndedEvent) -> None:
        self._transient_expires_at = None
        await self.refresh_idle_context()
        if self.state_machine.current_state == "BREAK_COMPANION":
            await self.broadcast(self.state_machine.to_idle())

    def bind_event_bus(self, bus: EventBus | None = None) -> None:
        target_bus = bus or event_bus
        self._bus = target_bus
        target_bus.subscribe(UserRepliedEvent, self._on_user_replied)
        target_bus.subscribe(NotificationAckedEvent, self._on_notification_acked)
        target_bus.subscribe(TransactionRecordedEvent, self._on_transaction_recorded)
        target_bus.subscribe(PomodoroUpdatedEvent, self._on_pomodoro_updated)
        target_bus.subscribe(AgentNotificationEvent, self._on_agent_notification)
        target_bus.subscribe(HabitLoggedEvent, self._on_habit_logged)
        target_bus.subscribe(ProactiveMessageEvent, self._on_proactive_message)
        target_bus.subscribe(BreakTriggeredEvent, self._on_break_triggered)
        target_bus.subscribe(BreakUpdatedEvent, self._on_break_updated)
        target_bus.subscribe(BreakEndedEvent, self._on_break_ended)
        self._subscribed = True


cubic_hub = CubicHub()
