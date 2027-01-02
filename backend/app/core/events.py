"""Lightweight asynchronous EventBus and domain events for module decoupling."""

import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, TypeVar

logger = logging.getLogger("core.events")

EventT = TypeVar("EventT")
EventHandler = Callable[[Any], Awaitable[None]]


def _utc_timestamp() -> int:
    """Return current UTC Unix timestamp in seconds."""
    return int(datetime.now(UTC).timestamp())


@dataclass(frozen=True, slots=True)
class UserRepliedEvent:
    """Published when a user sends a message in any channel (Web, Discord, etc.)."""

    channel: str
    conversation_id: int | None = None
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class TransactionRecordedEvent:
    """Published by finance module when a transaction is recorded."""

    title: str
    amount: float
    category: str
    currency: str = "TWD"
    today_spent: float = 0.0
    month_budget: float = 0.0
    month_remaining: float = 0.0
    top_categories: list[dict[str, Any]] = field(default_factory=list)
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class PomodoroUpdatedEvent:
    """Published by scheduler/pomodoro module when Pomodoro timer ticks or changes state."""

    task_title: str
    remaining_sec: int
    total_sec: int
    progress_pct: int
    status: str
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class ReminderTriggeredEvent:
    """Published by scheduler module when a scheduled item or reminder fires."""

    item_id: int
    kind: str
    title: str
    description: str = ""
    remind_at: str = ""
    message: str = ""
    category: str = "general"
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class ScheduleChangedEvent:
    """Published by scheduler module when a schedule item is created or updated."""

    item_id: int
    kind: str
    status: str = ""
    remind_rescheduled: bool = False
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class ScheduleDeletedEvent:
    """Published by scheduler module when a schedule item is deleted."""

    item_id: int
    kind: str
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class HabitChangedEvent:
    """Published by habits module when a habit is created or updated."""

    habit_id: int
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class HabitDeletedEvent:
    """Published by habits module when a habit is deleted."""

    habit_id: int
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class AgentNotificationEvent:
    """Published by agent module to push notifications or summaries to terminals."""

    title: str
    message: str
    level: str = "reminder"
    avatar_mood: str = "happy"
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class HabitLoggedEvent:
    """Published by habits module when a user logs a habit check-in."""

    habit_id: int
    habit_name: str
    count: int
    today_total: int
    target_per_day: int
    current_streak: int
    note: str = ""
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class ProactiveMessageEvent:
    """Published by proactive/reminder/report engines when a notification is pushed."""

    rule_id: int
    rule_name: str
    conversation_id: int | None = None
    message_id: int | None = None
    content: str = ""
    avatar_mood: str = "happy"
    notification_id: int | None = None
    chat_push: bool = True
    discord_push: bool = True
    persona_id: int | None = None
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class NotificationAckedEvent:
    """Published when a notification is marked done or dismissed from any channel."""

    notification_id: int
    status: str
    channel: str
    source_type: str = ""
    source_id: int | None = None
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class MemoryIndexRequestedEvent:
    """Published when a conversation message or diary entry should be vector-indexed."""

    source_type: str
    source_id: int
    conversation_id: int | None = None
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class MemoryDeleteRequestedEvent:
    """Published when conversation messages or diary entries are deleted and vectors must be cleaned."""

    source_type: str
    source_id: int | None = None
    conversation_id: int | None = None
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class ConversationTurnCompletedEvent:
    """Published by agent loop after persisting an assistant turn for fast-path L4 consolidation."""

    conversation_id: int
    message_id: int
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class BreakTriggeredEvent:
    """Published by presence engine when a micro or long wellness break begins."""

    break_id: str
    notification_id: int | None
    break_type: str
    title: str
    suggestion: str
    duration_sec: int
    avatar_action: str = "drink_water"
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class BreakUpdatedEvent:
    """Published every second while a break countdown is active."""

    break_id: str
    notification_id: int | None
    break_type: str
    title: str
    suggestion: str
    duration_sec: int
    remaining_sec: int
    progress_pct: int
    avatar_action: str = "drink_water"
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class BreakEndedEvent:
    """Published when an active break finishes, is marked done, snoozed, or skipped."""

    break_id: str
    outcome: str
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class BreakActionRequestedEvent:
    """Published by terminal gateways (e.g., HoloCubic keys) to act on the active break."""

    action: str
    channel: str = "cubic"
    break_id: str | None = None
    timestamp: int = field(default_factory=_utc_timestamp)


@dataclass(frozen=True, slots=True)
class ScheduleDeskVerdictRequestedEvent:
    """Published non-blockingly by presence/ to warm up Gate 3 schedule desk verdict cache."""

    schedule_id: int
    title: str
    description: str = ""
    end_utc_iso: str = ""
    timestamp: int = field(default_factory=_utc_timestamp)


class EventBus:
    """In-process async publish/subscribe event bus."""

    def __init__(self) -> None:
        self._subscribers: dict[type[Any], list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: type[EventT], handler: Callable[[EventT], Awaitable[None]]) -> None:
        """Register an async callback for a specific event class."""
        if handler not in self._subscribers[event_type]:
            self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: type[EventT], handler: Callable[[EventT], Awaitable[None]]) -> None:
        """Remove a previously registered async callback."""
        handlers = self._subscribers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)

    def clear(self) -> None:
        """Remove all subscribers (useful for test isolation)."""
        self._subscribers.clear()

    async def publish(self, event: Any) -> None:
        """Publish an event instance to all subscribers with per-handler exception isolation."""
        handlers = list(self._subscribers.get(type(event), []))
        for handler in handlers:
            try:
                await handler(event)
            except Exception:
                logger.exception("EventBus handler %r failed for %s", handler, type(event).__name__)


event_bus = EventBus()
