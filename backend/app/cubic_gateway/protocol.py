"""WebSocket protocol models and Unicode safe truncation for /ws/cubic (Architecture Section 4.2)."""

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


def truncate_unicode(text: str, max_chars: int) -> str:
    """Enforce strict Unicode code-point length caps; append '…' if truncated."""
    if not text:
        return ""
    cleaned = str(text).strip()
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[: max_chars - 1] + "…"


class ClientHello(BaseModel):
    """Client handshake message (Client -> Server)."""

    type: Literal["hello"] = "hello"
    client_type: Literal["virtual_web", "holocubic_hw"] = "virtual_web"
    device_id: str = "web-sim-01"
    capabilities: list[str] = Field(default_factory=lambda: ["display", "keys"])


class ClientKeyEvent(BaseModel):
    """Key press input from terminal (Client -> Server)."""

    type: Literal["key_event"] = "key_event"
    key: Literal["LEFT", "RIGHT", "UP", "DOWN", "HOME"]
    action: Literal["SHORT", "LONG"] = "SHORT"


class ClientPing(BaseModel):
    """Client heartbeat ping."""

    type: Literal["ping"] = "ping"


class ServerPong(BaseModel):
    """Server heartbeat pong response."""

    type: Literal["pong"] = "pong"
    timestamp: int = Field(default_factory=lambda: int(datetime.now(UTC).timestamp()))


# --- Payload Models for the 4 States ---


class IdlePayload(BaseModel):
    """Payload for IDLE state (Architecture Section 4.2)."""

    time_str: str = "20:24"
    date_str: str = "12/10 THU"
    mood: Literal["idle", "sleepy", "happy", "focus", "music"] = "idle"
    next_event: str = Field(default="無即將到來日程", max_length=24)
    unread_count: int = 0

    @classmethod
    def create(
        cls,
        time_str: str = "20:24",
        date_str: str = "12/10 THU",
        mood: Literal["idle", "sleepy", "happy", "focus", "music"] = "idle",
        next_event: str = "無即將到來日程",
        unread_count: int = 0,
    ) -> "IdlePayload":
        return cls(
            time_str=time_str,
            date_str=date_str,
            mood=mood,
            next_event=truncate_unicode(next_event, 24),
            unread_count=max(0, unread_count),
        )


class TopCategoryItem(BaseModel):
    """Category slice in finance popup (<= 4 items)."""

    name: str = Field(..., max_length=8)
    amount: float
    pct: int = Field(..., ge=0, le=100)
    color: str = "#F97316"

    @classmethod
    def create(cls, name: str, amount: float, pct: int, color: str = "#F97316") -> "TopCategoryItem":
        return cls(name=truncate_unicode(name, 8), amount=amount, pct=pct, color=color)


class LastTransactionItem(BaseModel):
    """Details of the recorded transaction."""

    title: str = Field(..., max_length=16)
    amount: float
    category: str = Field(..., max_length=8)
    currency: str = "TWD"

    @classmethod
    def create(cls, title: str, amount: float, category: str, currency: str = "TWD") -> "LastTransactionItem":
        return cls(
            title=truncate_unicode(title, 16),
            amount=amount,
            category=truncate_unicode(category, 8),
            currency=currency,
        )


class FinancePopupPayload(BaseModel):
    """Payload for FINANCE_POPUP state (ttl_sec = 12)."""

    last_tx: LastTransactionItem
    today_spent: float
    month_budget: float
    month_remaining: float
    top_categories: list[TopCategoryItem] = Field(default_factory=list, max_length=4)


class PomodoroPayload(BaseModel):
    """Payload for POMODORO state (ttl_sec = 0)."""

    task_title: str = Field(..., max_length=20)
    remaining_sec: int
    total_sec: int
    progress_pct: int
    status: str = "running"

    @classmethod
    def create(
        cls,
        task_title: str,
        remaining_sec: int,
        total_sec: int,
        progress_pct: int,
        status: str = "running",
    ) -> "PomodoroPayload":
        return cls(
            task_title=truncate_unicode(task_title, 20),
            remaining_sec=remaining_sec,
            total_sec=total_sec,
            progress_pct=progress_pct,
            status=status,
        )


class AgentNotifyPayload(BaseModel):
    """Payload for AGENT_NOTIFY state (ttl_sec = 15)."""

    notification_id: int | None = None
    level: str = "reminder"
    title: str = Field(..., max_length=16)
    message: str = Field(..., max_length=60)
    avatar_mood: str = "happy"

    @classmethod
    def create(
        cls,
        title: str,
        message: str,
        level: str = "reminder",
        avatar_mood: str = "happy",
        notification_id: int | None = None,
    ) -> "AgentNotifyPayload":
        return cls(
            notification_id=notification_id,
            level=level,
            title=truncate_unicode(title, 16),
            message=truncate_unicode(message, 60),
            avatar_mood=avatar_mood,
        )


class BreakCompanionPayload(BaseModel):
    """Payload for BREAK_COMPANION state (ttl_sec = 0; updated during countdown)."""

    break_id: str = "brk-preview"
    notification_id: int | None = None
    break_type: Literal["micro", "long"] = "micro"
    title: str = Field(default="20-20-20 護眼", max_length=16)
    suggestion: str = Field(default="眺望遠方 6 公尺外並喝一口溫水", max_length=48)
    duration_sec: int = 20
    remaining_sec: int = 20
    progress_pct: int = Field(default=0, ge=0, le=100)
    avatar_action: Literal["drink_water", "look_far", "stretch", "breathe"] = "drink_water"
    can_snooze: bool = True

    @classmethod
    def create(
        cls,
        *,
        break_id: str,
        title: str,
        suggestion: str,
        duration_sec: int,
        remaining_sec: int,
        progress_pct: int,
        break_type: str = "micro",
        avatar_action: str = "drink_water",
        notification_id: int | None = None,
        can_snooze: bool = True,
    ) -> "BreakCompanionPayload":
        btype: Literal["micro", "long"] = "long" if break_type == "long" else "micro"
        action = avatar_action if avatar_action in ("drink_water", "look_far", "stretch", "breathe") else "drink_water"
        return cls(
            break_id=break_id,
            notification_id=notification_id,
            break_type=btype,
            title=truncate_unicode(title, 16),
            suggestion=truncate_unicode(suggestion, 48),
            duration_sec=max(1, duration_sec),
            remaining_sec=max(0, remaining_sec),
            progress_pct=max(0, min(100, progress_pct)),
            avatar_action=action,  # type: ignore[arg-type]
            can_snooze=can_snooze,
        )


class ServerStateUpdate(BaseModel):
    """Unified broadcast wrapper (Server -> Client)."""

    type: Literal["state_update"] = "state_update"
    state: Literal["IDLE", "FINANCE_POPUP", "POMODORO", "AGENT_NOTIFY", "BREAK_COMPANION"]
    ttl_sec: int = 0
    timestamp: int = Field(default_factory=lambda: int(datetime.now(UTC).timestamp()))
    payload: dict[str, Any]
