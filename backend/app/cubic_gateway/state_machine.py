"""Five-state machine for Cubic terminals (IDLE, FINANCE_POPUP, POMODORO, AGENT_NOTIFY, BREAK_COMPANION)."""

from datetime import UTC, datetime, timedelta, timezone
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.cubic_gateway.protocol import (
    AgentNotifyPayload,
    BreakCompanionPayload,
    FinancePopupPayload,
    IdlePayload,
    LastTransactionItem,
    PomodoroPayload,
    ServerStateUpdate,
    TopCategoryItem,
)

CubicState = Literal["IDLE", "FINANCE_POPUP", "POMODORO", "AGENT_NOTIFY", "BREAK_COMPANION"]
STATE_ROTATION: tuple[CubicState, ...] = ("IDLE", "FINANCE_POPUP", "POMODORO", "AGENT_NOTIFY")

FALLBACK_OFFSETS = {
    "Asia/Taipei": 8,
    "Asia/Tokyo": 9,
    "UTC": 0,
    "Europe/Dublin": 0,
    "Europe/London": 0,
    "Europe/Berlin": 1,
    "America/New_York": -5,
}


def _now_in_tz(tz_name: str) -> datetime:
    now_utc = datetime.now(UTC)
    clean_tz = tz_name.strip() or "Asia/Taipei"
    try:
        return now_utc.astimezone(ZoneInfo(clean_tz))
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        hrs = FALLBACK_OFFSETS.get(clean_tz, 8)
        return now_utc.astimezone(timezone(timedelta(hours=hrs)))


class CubicStateMachine:
    """Maintains active Cubic display state, cached payloads, and key-press transitions."""

    def __init__(self) -> None:
        self.current_state: CubicState = "IDLE"
        self.current_ttl_sec: int = 0
        self.timezone_name: str = "Asia/Taipei"
        self.next_event_text: str = "無即將到來日程"
        self.unread_count: int = 0
        self.last_finance_payload: dict[str, Any] = FinancePopupPayload(
            last_tx=LastTransactionItem.create(title="尚無記錄", amount=0, category="其他"),
            today_spent=0,
            month_budget=0,
            month_remaining=0,
            top_categories=[],
        ).model_dump()
        self.last_pomodoro_payload: dict[str, Any] = PomodoroPayload.create(
            task_title="尚無進行中番茄鐘",
            remaining_sec=1500,
            total_sec=1500,
            progress_pct=0,
            status="idle",
        ).model_dump()
        self.last_notify_payload: dict[str, Any] = AgentNotifyPayload.create(
            title="W.A.S.A.T.",
            message="終端連線正常，隨時待命。",
            level="info",
            avatar_mood="happy",
        ).model_dump()
        self.last_break_payload: dict[str, Any] = BreakCompanionPayload.create(
            break_id="brk-init",
            title="20-20-20 護眼",
            suggestion="眺望遠方 6 公尺外並喝一口溫水。",
            duration_sec=20,
            remaining_sec=20,
            progress_pct=0,
        ).model_dump()

    def build_idle_payload(self) -> dict[str, Any]:
        """Build fresh IDLE payload with current user-timezone time, date, and next_event."""
        now = _now_in_tz(self.timezone_name)
        weekdays = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
        date_str = f"{now.strftime('%m/%d')} {weekdays[now.weekday()]}"
        mood = "sleepy" if (now.hour >= 23 or now.hour < 6) else "idle"
        return IdlePayload.create(
            time_str=now.strftime("%H:%M"),
            date_str=date_str,
            mood=mood,
            next_event=self.next_event_text,
            unread_count=self.unread_count,
        ).model_dump()

    def to_idle(self) -> ServerStateUpdate:
        """Switch terminal state back to IDLE."""
        self.current_state = "IDLE"
        self.current_ttl_sec = 0
        return ServerStateUpdate(
            state="IDLE",
            ttl_sec=0,
            payload=self.build_idle_payload(),
        )

    def to_finance_popup(
        self,
        *,
        title: str,
        amount: float,
        category: str,
        currency: str = "TWD",
        today_spent: float = 0.0,
        month_budget: float = 0.0,
        month_remaining: float = 0.0,
        top_categories: list[dict[str, Any]] | None = None,
        ttl_sec: int = 12,
    ) -> ServerStateUpdate:
        """Switch to FINANCE_POPUP state with strict Unicode truncation and <= 4 categories."""
        raw_cats = (top_categories or [])[:4]
        cats = [
            TopCategoryItem.create(
                name=str(c.get("name", "其他")),
                amount=float(c.get("amount", 0.0)),
                pct=int(c.get("pct", 0)),
                color=str(c.get("color", "#64748B")),
            )
            for c in raw_cats
        ]
        popup = FinancePopupPayload(
            last_tx=LastTransactionItem.create(
                title=title,
                amount=amount,
                category=category,
                currency=currency,
            ),
            today_spent=today_spent,
            month_budget=month_budget,
            month_remaining=month_remaining,
            top_categories=cats,
        )
        self.last_finance_payload = popup.model_dump()
        self.current_state = "FINANCE_POPUP"
        self.current_ttl_sec = ttl_sec
        return ServerStateUpdate(
            state="FINANCE_POPUP",
            ttl_sec=ttl_sec,
            payload=self.last_finance_payload,
        )

    def to_pomodoro(
        self,
        *,
        task_title: str,
        remaining_sec: int,
        total_sec: int,
        progress_pct: int,
        status: str,
    ) -> ServerStateUpdate:
        """Switch to POMODORO state (or return to IDLE if completed/aborted)."""
        pomo = PomodoroPayload.create(
            task_title=task_title,
            remaining_sec=remaining_sec,
            total_sec=total_sec,
            progress_pct=progress_pct,
            status=status,
        )
        self.last_pomodoro_payload = pomo.model_dump()
        if status in ("completed", "aborted"):
            return self.to_idle()
        self.current_state = "POMODORO"
        self.current_ttl_sec = 0
        return ServerStateUpdate(
            state="POMODORO",
            ttl_sec=0,
            payload=self.last_pomodoro_payload,
        )

    def to_agent_notify(
        self,
        *,
        title: str,
        message: str,
        level: str = "reminder",
        avatar_mood: str = "happy",
        ttl_sec: int = 15,
        notification_id: int | None = None,
    ) -> ServerStateUpdate:
        """Switch to AGENT_NOTIFY popup state."""
        notify = AgentNotifyPayload.create(
            title=title,
            message=message,
            level=level,
            avatar_mood=avatar_mood,
            notification_id=notification_id,
        )
        self.last_notify_payload = notify.model_dump()
        self.unread_count += 1
        self.current_state = "AGENT_NOTIFY"
        self.current_ttl_sec = ttl_sec
        return ServerStateUpdate(
            state="AGENT_NOTIFY",
            ttl_sec=ttl_sec,
            payload=self.last_notify_payload,
        )

    def to_break_companion(
        self,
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
    ) -> ServerStateUpdate:
        """Switch to BREAK_COMPANION countdown screen with strict Unicode caps."""
        brk = BreakCompanionPayload.create(
            break_id=break_id,
            title=title,
            suggestion=suggestion,
            duration_sec=duration_sec,
            remaining_sec=remaining_sec,
            progress_pct=progress_pct,
            break_type=break_type,
            avatar_action=avatar_action,
            notification_id=notification_id,
            can_snooze=can_snooze,
        )
        self.last_break_payload = brk.model_dump()
        self.current_state = "BREAK_COMPANION"
        self.current_ttl_sec = 0
        return ServerStateUpdate(state="BREAK_COMPANION", ttl_sec=0, payload=self.last_break_payload)

    def get_current_snapshot(self) -> ServerStateUpdate:
        """Return the active state_update frame for newly connected terminals."""
        if self.current_state == "FINANCE_POPUP":
            payload = self.last_finance_payload
        elif self.current_state == "POMODORO":
            payload = self.last_pomodoro_payload
        elif self.current_state == "AGENT_NOTIFY":
            payload = self.last_notify_payload
        elif self.current_state == "BREAK_COMPANION":
            payload = self.last_break_payload
        else:
            payload = self.build_idle_payload()
        return ServerStateUpdate(
            state=self.current_state,
            ttl_sec=self.current_ttl_sec,
            payload=payload,
        )

    def handle_key(self, key: str, action: str) -> ServerStateUpdate:
        """Process physical/virtual key events (HOME -> IDLE, LEFT/RIGHT -> cycle views)."""
        if key == "HOME":
            self.unread_count = 0
            return self.to_idle()

        if key in ("UP", "DOWN") and self.current_state == "AGENT_NOTIFY":
            self.unread_count = 0
            return self.to_idle()

        if key in ("LEFT", "RIGHT") and action in ("SHORT", "LONG"):
            idx = STATE_ROTATION.index(self.current_state) if self.current_state in STATE_ROTATION else 0
            step = -1 if key == "LEFT" else 1
            next_state = STATE_ROTATION[(idx + step) % len(STATE_ROTATION)]
            self.current_state = next_state
            self.current_ttl_sec = 0
            return self.get_current_snapshot()

        return self.get_current_snapshot()
