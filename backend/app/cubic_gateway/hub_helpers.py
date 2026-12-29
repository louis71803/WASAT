"""Helper dataclasses and state-transition guards for CubicHub (depends only on core/)."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from fastapi import WebSocket

from app.core.events import PomodoroUpdatedEvent
from app.cubic_gateway.protocol import ServerStateUpdate
from app.cubic_gateway.state_machine import CubicStateMachine


@dataclass
class ConnectedTerminal:
    """Metadata for a connected Cubic WebSocket client."""

    websocket: WebSocket
    client_type: str = "virtual_web"
    device_id: str = "unknown"
    capabilities: list[str] = field(default_factory=lambda: ["display", "keys"])
    connected_at: int = field(default_factory=lambda: int(datetime.now(UTC).timestamp()))


def restore_after_transient(sm: CubicStateMachine) -> ServerStateUpdate:
    """Return to active POMODORO if one is running/paused, otherwise IDLE."""
    pomo_status = str(sm.last_pomodoro_payload.get("status", "idle"))
    if pomo_status in ("running", "paused"):
        sm.current_state = "POMODORO"
        sm.current_ttl_sec = 0
        return sm.get_current_snapshot()
    return sm.to_idle()


def apply_pomodoro_event_preserving_transient(
    sm: CubicStateMachine,
    event: PomodoroUpdatedEvent,
    transient_expires_at: float | None,
    now_ts: float | None = None,
) -> tuple[ServerStateUpdate | None, float | None]:
    """Update Pomodoro payload without clobbering active AGENT_NOTIFY / FINANCE_POPUP TTL."""
    ref_ts = now_ts if now_ts is not None else datetime.now(UTC).timestamp()
    in_transient = (
        sm.current_state in ("AGENT_NOTIFY", "FINANCE_POPUP")
        and transient_expires_at is not None
        and ref_ts < transient_expires_at
    )
    if in_transient and event.status not in ("completed", "aborted"):
        prev_state = sm.current_state
        prev_ttl = sm.current_ttl_sec
        sm.to_pomodoro(
            task_title=event.task_title,
            remaining_sec=event.remaining_sec,
            total_sec=event.total_sec,
            progress_pct=event.progress_pct,
            status=event.status,
        )
        sm.current_state = prev_state
        sm.current_ttl_sec = prev_ttl
        return None, transient_expires_at

    update = sm.to_pomodoro(
        task_title=event.task_title,
        remaining_sec=event.remaining_sec,
        total_sec=event.total_sec,
        progress_pct=event.progress_pct,
        status=event.status,
    )
    return update, None
