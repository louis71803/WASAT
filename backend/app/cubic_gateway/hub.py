"""WebSocket Connection Hub and EventBus subscriber for Virtual & Real HoloCubic terminals."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from fastapi import WebSocket

from app.core.events import (
    AgentNotificationEvent,
    EventBus,
    PomodoroUpdatedEvent,
    ReminderTriggeredEvent,
    TransactionRecordedEvent,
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

    async def connect(self, websocket: WebSocket) -> None:
        """Accept a WebSocket connection and send the current state snapshot."""
        await websocket.accept()
        self._clients[websocket] = ConnectedTerminal(websocket=websocket)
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
        await self.broadcast(update)

    async def _on_pomodoro_updated(self, event: PomodoroUpdatedEvent) -> None:
        update = self.state_machine.to_pomodoro(
            task_title=event.task_title,
            remaining_sec=event.remaining_sec,
            total_sec=event.total_sec,
            progress_pct=event.progress_pct,
            status=event.status,
        )
        await self.broadcast(update)

    async def _on_reminder_triggered(self, event: ReminderTriggeredEvent) -> None:
        update = self.state_machine.to_agent_notify(
            title=event.title,
            message=event.message,
            level=event.kind,
            avatar_mood="happy",
            ttl_sec=15,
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
        await self.broadcast(update)

    def bind_event_bus(self, bus: EventBus | None = None) -> None:
        """Subscribe CubicHub handlers to the core EventBus."""
        target_bus = bus or event_bus
        target_bus.subscribe(TransactionRecordedEvent, self._on_transaction_recorded)
        target_bus.subscribe(PomodoroUpdatedEvent, self._on_pomodoro_updated)
        target_bus.subscribe(ReminderTriggeredEvent, self._on_reminder_triggered)
        target_bus.subscribe(AgentNotificationEvent, self._on_agent_notification)
        self._subscribed = True


cubic_hub = CubicHub()
