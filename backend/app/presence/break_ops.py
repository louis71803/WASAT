"""State dataclasses, timestamp helpers, and break lifecycle helpers for PresenceBreakEngine."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import aiosqlite

from app.core.events import (
    BreakEndedEvent,
    BreakTriggeredEvent,
    EventBus,
    ProactiveMessageEvent,
)
from app.notifications.service import acknowledge_notification, create_notification
from app.presence.ideas import pick_break_idea
from app.presence.schemas import (
    ActiveBreakResponse,
    BreakAction,
    BreakAvatarAction,
    BreakConfig,
    BreakType,
    PresenceSource,
    PresenceState,
    PresenceStatusResponse,
)


@dataclass
class HeartbeatSample:
    """In-memory host or browser heartbeat reading."""

    device_id: str
    os_type: str
    idle_sec: int
    is_fullscreen: bool
    source: PresenceSource
    received_at: datetime


@dataclass
class ActiveBreak:
    """Volatile state for an in-progress micro or long wellness break."""

    break_id: str
    notification_id: int | None
    break_type: BreakType
    title: str
    suggestion: str
    duration_sec: int
    avatar_action: BreakAvatarAction
    started_at: datetime


def utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def fmt_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_active_break_resp(ab: ActiveBreak | None, now: datetime) -> ActiveBreakResponse | None:
    if ab is None:
        return None
    elapsed = max(0, int((now - ab.started_at).total_seconds()))
    remaining = max(0, ab.duration_sec - elapsed)
    pct = min(100, int(elapsed * 100 / max(1, ab.duration_sec)))
    return ActiveBreakResponse(
        break_id=ab.break_id,
        notification_id=ab.notification_id,
        break_type=ab.break_type,
        title=ab.title,
        suggestion=ab.suggestion,
        duration_sec=ab.duration_sec,
        remaining_sec=remaining,
        progress_pct=pct,
        avatar_action=ab.avatar_action,
        started_at=fmt_utc(ab.started_at),
    )


async def start_break_session(
    db: aiosqlite.Connection,
    *,
    bus: EventBus,
    cfg: BreakConfig,
    break_type: BreakType,
    idea_index: int,
    now: datetime,
) -> ActiveBreak:
    """Create a break notification, construct ActiveBreak, and publish BreakTriggeredEvent."""
    idea = pick_break_idea(break_type, idea_index)
    duration_sec = cfg.break_long_duration_sec if break_type == "long" else cfg.break_micro_duration_sec
    notif = await create_notification(
        db,
        source_type="break",
        title=idea.title,
        message=idea.suggestion,
        avatar_mood="happy",
        ttl_hours=1,
        now_utc=now,
    )
    break_id = f"brk-{int(now.timestamp())}-{notif.id}"
    ab = ActiveBreak(
        break_id=break_id,
        notification_id=notif.id,
        break_type=break_type,
        title=idea.title,
        suggestion=idea.suggestion,
        duration_sec=duration_sec,
        avatar_action=idea.avatar_action,
        started_at=now,
    )
    await bus.publish(
        BreakTriggeredEvent(
            break_id=break_id,
            notification_id=notif.id,
            break_type=break_type,
            title=idea.title,
            suggestion=idea.suggestion,
            duration_sec=duration_sec,
            avatar_action=idea.avatar_action,
        )
    )
    if cfg.break_notify_discord:
        await bus.publish(
            ProactiveMessageEvent(
                rule_id=0,
                rule_name=idea.title,
                content=idea.suggestion,
                avatar_mood="happy",
                notification_id=notif.id,
            )
        )
    return ab


async def settle_break_action(
    db: aiosqlite.Connection,
    *,
    bus: EventBus,
    ab: ActiveBreak,
    cfg: BreakConfig,
    action: BreakAction,
    channel: str,
    now: datetime,
) -> tuple[str, bool, datetime | None]:
    """Apply done/snooze/skip to notification & EventBus; return (outcome, reset_timers, snooze_until)."""
    notif_id = ab.notification_id
    if action == "done":
        if notif_id is not None:
            await acknowledge_notification(db, notif_id, "done", channel=channel, now_utc=now)
        outcome, reset_timers, snooze_until = "done", True, None
    elif action == "snooze":
        outcome = "snoozed"
        reset_timers = False
        snooze_until = now + timedelta(minutes=cfg.break_snooze_min)
    else:
        if notif_id is not None:
            await acknowledge_notification(db, notif_id, "dismissed", channel=channel, now_utc=now)
        outcome, reset_timers, snooze_until = "skipped", True, None

    await bus.publish(BreakEndedEvent(break_id=ab.break_id, outcome=outcome))
    return outcome, reset_timers, snooze_until


async def tick_active_break_session(
    db: aiosqlite.Connection,
    *,
    bus: EventBus,
    ab: ActiveBreak,
    now: datetime,
) -> bool:
    """Publish BreakUpdatedEvent or finalize completed break; return True if break ended."""
    from app.core.events import BreakUpdatedEvent

    snap = build_active_break_resp(ab, now)
    assert snap is not None
    if snap.remaining_sec <= 0:
        if ab.notification_id is not None:
            await acknowledge_notification(db, ab.notification_id, "done", channel="system", now_utc=now)
        await bus.publish(BreakEndedEvent(break_id=ab.break_id, outcome="completed"))
        return True
    await bus.publish(
        BreakUpdatedEvent(
            break_id=snap.break_id,
            notification_id=snap.notification_id,
            break_type=snap.break_type,
            title=snap.title,
            suggestion=snap.suggestion,
            duration_sec=snap.duration_sec,
            remaining_sec=snap.remaining_sec,
            progress_pct=snap.progress_pct,
            avatar_action=snap.avatar_action,
        )
    )
    return False


def build_status_response(
    *,
    cfg: BreakConfig,
    sample: HeartbeatSample | None,
    host_connected: bool = False,
    active_break: ActiveBreak | None,
    continuous_active_sec: float,
    since_last_micro_sec: float,
    since_last_long_sec: float,
    snooze_until: datetime | None,
    paused_reason: str | None,
    now: datetime,
) -> PresenceStatusResponse:
    """Assemble PresenceStatusResponse from current in-memory engine fields."""
    pstate: PresenceState = "away" if sample is None else (
        "idle" if sample.idle_sec >= cfg.break_idle_pause_sec else "active"
    )
    next_micro: int | None = None
    next_long: int | None = None
    if cfg.break_engine_enabled:
        next_micro = max(0, int(cfg.break_micro_interval_min * 60 - since_last_micro_sec))
        next_long = max(0, int(cfg.break_long_interval_min * 60 - since_last_long_sec))
        if snooze_until and now < snooze_until:
            rem = max(0, int((snooze_until - now).total_seconds()))
            next_micro, next_long = max(next_micro, rem), max(next_long, rem)
    return PresenceStatusResponse(
        presence_state=pstate,
        source=sample.source if sample else None,
        host_connected=host_connected,
        device_id=sample.device_id if sample else None,
        os_type=sample.os_type if sample else None,
        idle_sec=sample.idle_sec if sample else 0,
        is_fullscreen=sample.is_fullscreen if sample else False,
        last_heartbeat_at=fmt_utc(sample.received_at) if sample else None,
        continuous_active_sec=int(continuous_active_sec),
        next_micro_in_sec=next_micro,
        next_long_in_sec=next_long,
        active_break=build_active_break_resp(active_break, now),
        paused_reason=paused_reason,
        config=cfg,
    )

