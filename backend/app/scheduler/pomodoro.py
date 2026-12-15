"""Pomodoro session management using UTC wall-clock timing and EventBus progress broadcast."""

import asyncio
from datetime import UTC, datetime

import aiosqlite

from app.core.database import get_db_connection
from app.core.events import AgentNotificationEvent, PomodoroUpdatedEvent, event_bus
from app.scheduler.schemas import PomodoroStatusResponse


def _parse_utc(ts: str) -> datetime:
    """Parse an ISO timestamp into a timezone-aware UTC datetime."""
    dt = datetime.fromisoformat(ts)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


class PomodoroManager:
    """In-memory wall-clock Pomodoro timer engine persisting sessions into SQLite."""

    def __init__(self) -> None:
        self.session_id: int | None = None
        self.task_title: str = "Focus Session"
        self.duration_sec: int = 1500
        self.elapsed_sec: int = 0
        self.status: str = "idle"
        self.started_at: str | None = None
        self.ended_at: str | None = None
        self.paused_at: str | None = None
        self.accumulated_paused_sec: float = 0.0
        self._completion_emitted: bool = False
        self._ticker_task: asyncio.Task[None] | None = None
        self._finalize_task: asyncio.Task[None] | None = None

    def reset(self) -> None:
        """Reset manager to idle (primarily for test isolation)."""
        self._cancel_ticker()
        if self._finalize_task and not self._finalize_task.done():
            self._finalize_task.cancel()
        self._finalize_task = None
        self.session_id = None
        self.task_title = "Focus Session"
        self.duration_sec = 1500
        self.elapsed_sec = 0
        self.status = "idle"
        self.started_at = None
        self.ended_at = None
        self.paused_at = None
        self.accumulated_paused_sec = 0.0
        self._completion_emitted = False

    def _compute_wall_elapsed(self, now: datetime | None = None) -> int:
        """Compute true elapsed seconds from UTC wall clock minus accumulated pauses."""
        if self.status in ("idle", "completed", "aborted") or not self.started_at:
            return self.elapsed_sec
        start_dt = _parse_utc(self.started_at)
        ref_dt = _parse_utc(self.paused_at) if (self.status == "paused" and self.paused_at) else (now or datetime.now(UTC))
        raw = (ref_dt - start_dt).total_seconds() - self.accumulated_paused_sec
        return max(0, min(self.duration_sec, int(raw)))

    def _calc_progress(self) -> tuple[int, int]:
        rem = max(0, self.duration_sec - self.elapsed_sec)
        pct = min(100, int((self.elapsed_sec / max(1, self.duration_sec)) * 100))
        return rem, pct

    def _schedule_completion_finalize(self) -> None:
        """Schedule async DB persistence & EventBus broadcast if running inside an event loop."""
        if self._completion_emitted or (self._finalize_task and not self._finalize_task.done()):
            return
        try:
            loop = asyncio.get_running_loop()
            self._finalize_task = loop.create_task(self._finalize_completion())
        except RuntimeError:
            pass

    def get_status(self) -> PomodoroStatusResponse:
        """Return real-time Pomodoro status computed from UTC wall clock."""
        if self.status == "running" and self.started_at:
            self.elapsed_sec = self._compute_wall_elapsed()
            if self.elapsed_sec >= self.duration_sec:
                self.status = "completed"
                self.elapsed_sec = self.duration_sec
                if self.ended_at is None:
                    self.ended_at = datetime.now(UTC).isoformat()
                self._cancel_ticker()
                self._schedule_completion_finalize()

        rem, pct = self._calc_progress()
        return PomodoroStatusResponse(
            session_id=self.session_id,
            task_title=self.task_title,
            duration_sec=self.duration_sec,
            elapsed_sec=self.elapsed_sec,
            remaining_sec=rem,
            progress_pct=pct,
            status=self.status,  # type: ignore[arg-type]
            started_at=self.started_at,
            ended_at=self.ended_at,
        )

    async def _emit_event(self) -> None:
        rem, pct = self._calc_progress()
        await event_bus.publish(
            PomodoroUpdatedEvent(
                task_title=self.task_title,
                remaining_sec=rem,
                total_sec=self.duration_sec,
                progress_pct=pct,
                status=self.status,
            )
        )

    def _cancel_ticker(self) -> None:
        if self._ticker_task and not self._ticker_task.done():
            self._ticker_task.cancel()
        self._ticker_task = None

    async def _finalize_completion(self) -> None:
        """Idempotently persist completion and broadcast completion events exactly once."""
        if self._completion_emitted:
            return
        self._completion_emitted = True
        self.status = "completed"
        self.elapsed_sec = self.duration_sec
        if self.ended_at is None:
            self.ended_at = datetime.now(UTC).isoformat()
        await self._persist_session()
        await self._emit_event()
        await event_bus.publish(
            AgentNotificationEvent(
                title="番茄鐘完成",
                message=f"已完成專注任務：{self.task_title}，休息一下吧！",
                level="reminder",
                avatar_mood="happy",
            )
        )

    async def _run_ticker(self) -> None:
        try:
            while self.status == "running":
                await asyncio.sleep(1.0)
                if self.status != "running":
                    return
                self.elapsed_sec = self._compute_wall_elapsed()
                if self.elapsed_sec >= self.duration_sec:
                    await self._finalize_completion()
                    return
                await self._emit_event()
        except asyncio.CancelledError:
            pass

    async def _persist_session(self) -> None:
        if self.session_id is not None:
            async with get_db_connection() as conn:
                await conn.execute(
                    """
                    UPDATE pomodoro_sessions
                    SET elapsed_sec = ?, status = ?, ended_at = ?
                    WHERE id = ?
                    """,
                    (self.elapsed_sec, self.status, self.ended_at, self.session_id),
                )
                await conn.commit()

    async def start(
        self,
        task_title: str,
        duration_sec: int,
        db: aiosqlite.Connection | None = None,
    ) -> PomodoroStatusResponse:
        self._cancel_ticker()
        self.task_title = task_title.strip() or "Focus Session"
        self.duration_sec = max(1, duration_sec)
        self.elapsed_sec = 0
        self.status = "running"
        self.started_at = datetime.now(UTC).isoformat()
        self.ended_at = None
        self.paused_at = None
        self.accumulated_paused_sec = 0.0
        self._completion_emitted = False

        async def _insert(conn: aiosqlite.Connection) -> int:
            cursor = await conn.execute(
                """
                INSERT INTO pomodoro_sessions (
                    task_title, duration_sec, elapsed_sec, status, started_at
                )
                VALUES (?, ?, ?, 'running', ?)
                """,
                (self.task_title, self.duration_sec, 0, self.started_at),
            )
            await conn.commit()
            return cursor.lastrowid or 1

        if db is not None:
            self.session_id = await _insert(db)
        else:
            async with get_db_connection() as conn:
                self.session_id = await _insert(conn)

        await self._emit_event()
        self._ticker_task = asyncio.create_task(self._run_ticker())
        return self.get_status()

    async def pause(self) -> PomodoroStatusResponse:
        if self.status == "running":
            self.elapsed_sec = self._compute_wall_elapsed()
            if self.elapsed_sec >= self.duration_sec:
                self._cancel_ticker()
                await self._finalize_completion()
                return self.get_status()
            self.paused_at = datetime.now(UTC).isoformat()
            self.status = "paused"
            self._cancel_ticker()
            await self._persist_session()
            await self._emit_event()
        return self.get_status()

    async def resume(self) -> PomodoroStatusResponse:
        if self.status == "paused":
            if self.paused_at:
                pause_dt = _parse_utc(self.paused_at)
                self.accumulated_paused_sec += max(0.0, (datetime.now(UTC) - pause_dt).total_seconds())
                self.paused_at = None
            self.status = "running"
            await self._emit_event()
            self._ticker_task = asyncio.create_task(self._run_ticker())
        return self.get_status()

    async def stop(self) -> PomodoroStatusResponse:
        if self.status in ("running", "paused"):
            self.elapsed_sec = self._compute_wall_elapsed()
            self.status = "aborted"
            self.ended_at = datetime.now(UTC).isoformat()
            self.paused_at = None
            self._cancel_ticker()
            await self._persist_session()
            await self._emit_event()
        return self.get_status()


pomodoro_manager = PomodoroManager()
