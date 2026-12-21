"""In-memory wall-clock presence tracker and 20-20-20 wellness break state machine."""

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime

import aiosqlite

from app.core.database import get_db_connection
from app.core.events import (
    BreakActionRequestedEvent,
    BreakEndedEvent,
    EventBus,
    NotificationAckedEvent,
    event_bus,
)
from app.presence.away_guard import evaluate_break_pause_reason
from app.presence.break_ops import (
    ActiveBreak,
    HeartbeatSample,
    build_active_break_resp,
    build_status_response,
    settle_break_action,
    start_break_session,
    tick_active_break_session,
    utc_now,
)
from app.presence.config import get_break_config
from app.presence.schemas import (
    ActiveBreakResponse,
    BreakAction,
    BreakConfig,
    BreakType,
    PresenceHeartbeatRequest,
    PresenceStatusResponse,
)

HEARTBEAT_TTL_SEC = 60
logger = logging.getLogger(__name__)


class PresenceBreakEngine:
    """Tracks host/browser presence in memory and schedules evidence-based breaks."""

    def __init__(self) -> None:
        self._bus: EventBus = event_bus
        self._db_factory: Callable[[], AbstractAsyncContextManager[aiosqlite.Connection]] = get_db_connection
        self._task: asyncio.Task[None] | None = None
        self._bg_tasks: set[asyncio.Task[None]] = set()
        self.reset_runtime()

    def reset_runtime(self) -> None:
        """Reset volatile in-memory tracking state."""
        self._host_heartbeat: HeartbeatSample | None = None
        self._browser_heartbeat: HeartbeatSample | None = None
        self._last_tick_at: datetime | None = None
        self._away_since: datetime | None = None
        self._snooze_until: datetime | None = None
        self.continuous_active_sec = self.since_last_micro_sec = self.since_last_long_sec = 0.0
        self.active_break: ActiveBreak | None = None
        self._settling_break_id: str | None = None
        self.paused_reason: str | None = None
        self._idea_cursor: int = 0

    def record_heartbeat(self, req: PresenceHeartbeatRequest, now_utc: datetime | None = None) -> None:
        """Record a presence heartbeat into independent host/browser slots (zero SQLite writes)."""
        now = utc_now(now_utc)
        sample = HeartbeatSample(
            device_id=req.device_id.strip() or "unknown", os_type=req.os_type.strip().lower() or "unknown",
            idle_sec=max(0, int(req.idle_sec)), is_fullscreen=bool(req.is_fullscreen), source=req.source, received_at=now,
        )
        if req.source == "host_agent":
            self._host_heartbeat = sample
        else:
            self._browser_heartbeat = sample
        if self._last_tick_at is None:
            self._last_tick_at = now

    @staticmethod
    def _is_fresh(sample: HeartbeatSample | None, now: datetime) -> bool:
        return sample is not None and (now - sample.received_at).total_seconds() <= HEARTBEAT_TTL_SEC

    def _effective_sample(self, now: datetime) -> HeartbeatSample | None:
        """Strictly prioritize fresh host_agent heartbeats over browser fallback."""
        if self._is_fresh(self._host_heartbeat, now):
            return self._host_heartbeat
        if self._is_fresh(self._browser_heartbeat, now):
            return self._browser_heartbeat
        return None

    def apply_config(self, cfg: BreakConfig, now_utc: datetime | None = None) -> None:
        """Immediately synchronize in-memory engine state after PUT /presence/config."""
        now = utc_now(now_utc)
        self.paused_reason = None
        if not cfg.break_engine_enabled:
            self._snooze_until = None
            self._last_tick_at = None
        elif self._last_tick_at is None:
            self._last_tick_at = now

    def _reset_timers(self, *, reset_long: bool = True, reset_continuous: bool = True) -> None:
        self.since_last_micro_sec = 0.0
        if reset_long:
            self.since_last_long_sec = 0.0
        if reset_continuous:
            self.continuous_active_sec = 0.0

    async def get_status(self, db: aiosqlite.Connection, now_utc: datetime | None = None) -> PresenceStatusResponse:
        """Build current presence & wellness break countdown status with real-time wall-clock delta."""
        now = utc_now(now_utc)
        cfg = await get_break_config(db)
        sample = self._effective_sample(now)
        host_connected = self._is_fresh(self._host_heartbeat, now)
        pending_dt = 0.0
        if (
            cfg.break_engine_enabled
            and self.active_break is None
            and self.paused_reason is None
            and sample is not None
            and sample.idle_sec < cfg.break_idle_pause_sec
            and self._last_tick_at is not None
        ):
            pending_dt = max(0.0, (now - self._last_tick_at).total_seconds())
        return build_status_response(
            cfg=cfg, sample=sample, host_connected=host_connected, active_break=self.active_break,
            continuous_active_sec=self.continuous_active_sec + pending_dt,
            since_last_micro_sec=self.since_last_micro_sec + pending_dt,
            since_last_long_sec=self.since_last_long_sec + pending_dt,
            snooze_until=self._snooze_until, paused_reason=self.paused_reason, now=now,
        )

    async def trigger_break(
        self, db: aiosqlite.Connection, break_type: BreakType, now_utc: datetime | None = None
    ) -> ActiveBreakResponse:
        """Start a micro or long break immediately and publish BreakTriggeredEvent asynchronously."""
        now = utc_now(now_utc)
        cfg = await get_break_config(db)
        ab, triggered_event = await start_break_session(
            db, bus=self._bus, cfg=cfg, break_type=break_type, idea_index=self._idea_cursor, now=now, publish_now=False
        )
        self.active_break = ab
        self._idea_cursor += 1
        self.paused_reason = None
        self._snooze_until = None
        task = asyncio.create_task(self._bus.publish(triggered_event))
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)
        resp = build_active_break_resp(self.active_break, now)
        assert resp is not None
        return resp

    async def wait_pending_events(self) -> None:
        """Await any background BreakTriggeredEvent dispatch tasks (useful for deterministic tests)."""
        if self._bg_tasks:
            await asyncio.gather(*list(self._bg_tasks), return_exceptions=True)

    async def handle_break_action(
        self,
        db: aiosqlite.Connection,
        action: BreakAction,
        *,
        channel: str = "web",
        now_utc: datetime | None = None,
    ) -> str | None:
        """Apply done, snooze, or skip to the currently active break."""
        now = utc_now(now_utc)
        ab = self.active_break
        if ab is None:
            return None
        cfg = await get_break_config(db)
        self.active_break = None
        outcome, reset_timers, snooze_until = await settle_break_action(
            db, bus=self._bus, ab=ab, cfg=cfg, action=action, channel=channel, now=now
        )
        if reset_timers:
            is_long = ab.break_type == "long"
            self._reset_timers(reset_long=is_long, reset_continuous=is_long)
        if snooze_until is not None:
            self._snooze_until = snooze_until
        return outcome

    async def tick(self, db: aiosqlite.Connection, now_utc: datetime | None = None) -> None:
        """Advance active break countdown or wall-clock sedentary timers."""
        now = utc_now(now_utc)
        prev_tick, self._last_tick_at = self._last_tick_at, now
        if self.active_break is not None:
            ab = self.active_break
            self._settling_break_id = ab.break_id
            try:
                ended = await tick_active_break_session(db, bus=self._bus, ab=ab, now=now)
            finally:
                self._settling_break_id = None
            if ended:
                self.active_break = None
                is_long = ab.break_type == "long"
                self._reset_timers(reset_long=is_long, reset_continuous=is_long)
            return

        cfg = await get_break_config(db)
        sample = self._effective_sample(now)
        if not cfg.break_engine_enabled:
            self.paused_reason = None
            self._last_tick_at = None
            return
        if sample is None:
            self.paused_reason = None
            if self._away_since is None:
                self._away_since = now
            elif (now - self._away_since).total_seconds() >= cfg.break_idle_reset_sec:
                self._reset_timers()
            return

        self._away_since = None
        if sample.idle_sec >= cfg.break_idle_reset_sec:
            self._reset_timers()
            self.paused_reason = None
            return
        if sample.idle_sec >= cfg.break_idle_pause_sec:
            self.paused_reason = None
            return

        dt = max(0.0, (now - prev_tick).total_seconds()) if prev_tick is not None else 0.0
        self.continuous_active_sec += dt
        self.since_last_micro_sec += dt
        self.since_last_long_sec += dt
        if self._snooze_until and now < self._snooze_until:
            return

        due_type: BreakType | None = (
            "long" if self.since_last_long_sec >= cfg.break_long_interval_min * 60
            else ("micro" if self.since_last_micro_sec >= cfg.break_micro_interval_min * 60 else None)
        )
        if due_type is None:
            self.paused_reason = None
            return

        pause_reason = await evaluate_break_pause_reason(db, cfg=cfg, is_fullscreen=sample.is_fullscreen, now=now)
        if pause_reason is not None:
            self.paused_reason = pause_reason
            return
        await self.trigger_break(db, due_type, now_utc=now)

    async def _on_break_action_requested(self, event: BreakActionRequestedEvent) -> None:
        if event.action not in ("done", "snooze", "skip"):
            return
        async with self._db_factory() as db:
            await self.handle_break_action(db, event.action, channel=event.channel)  # type: ignore[arg-type]

    async def _on_notification_acked(self, event: NotificationAckedEvent) -> None:
        ab = self.active_break
        if ab is None or ab.notification_id != event.notification_id or ab.break_id == self._settling_break_id:
            return
        self.active_break = None
        is_long = ab.break_type == "long"
        self._reset_timers(reset_long=is_long, reset_continuous=is_long)
        outcome = "done" if event.status == "done" else "skipped"
        await self._bus.publish(BreakEndedEvent(break_id=ab.break_id, outcome=outcome))

    def bind_event_bus(
        self,
        bus: EventBus | None = None,
        db_factory: Callable[[], AbstractAsyncContextManager[aiosqlite.Connection]] | None = None,
    ) -> None:
        self._bus = bus or event_bus
        if db_factory is not None:
            self._db_factory = db_factory
        self._bus.subscribe(BreakActionRequestedEvent, self._on_break_action_requested)
        self._bus.subscribe(NotificationAckedEvent, self._on_notification_acked)

    async def _run_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(1.0 if self.active_break is not None else 5.0)
                try:
                    async with self._db_factory() as db:
                        await self.tick(db)
                except (aiosqlite.Error, RuntimeError, ValueError) as exc:
                    logger.debug("Presence break tick error: %s", exc)
        except asyncio.CancelledError:
            pass

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run_loop())

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
        self._task = None


presence_engine = PresenceBreakEngine()
