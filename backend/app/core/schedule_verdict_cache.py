"""Pure in-memory TTL cache for semantic schedule desk-work verdicts (zero business imports)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

MAX_CACHE_ENTRIES = 256


def _ensure_utc(dt: datetime | None) -> datetime:
    base = dt or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def normalize_schedule_key(schedule_id: int, title: str) -> tuple[int, str]:
    """Build canonical cache key (schedule_id, normalized_title)."""
    return (int(schedule_id), (title or "").strip().lower())


@dataclass(frozen=True, slots=True)
class CachedDeskVerdict:
    is_desk: bool
    reason: str
    expires_at_utc: datetime


class ScheduleVerdictCache:
    """In-memory schedule desk-work verdict cache shared by proactive/ and presence/."""

    def __init__(self, max_entries: int = MAX_CACHE_ENTRIES) -> None:
        self._max_entries = max_entries
        self._entries: dict[tuple[int, str], CachedDeskVerdict] = {}
        self._in_flight: set[tuple[int, str]] = set()

    def get(self, schedule_id: int, title: str, now_utc: datetime | None = None) -> bool | None:
        """Return cached is_desk verdict if present and unexpired, else None."""
        ref_utc = _ensure_utc(now_utc)
        key = normalize_schedule_key(schedule_id, title)
        item = self._entries.get(key)
        if item is None:
            return None
        if item.expires_at_utc <= ref_utc:
            self._entries.pop(key, None)
            return None
        return item.is_desk

    def set(
        self, schedule_id: int, title: str, is_desk: bool, expires_at_utc: datetime, reason: str = ""
    ) -> None:
        """Store verdict until expires_at_utc with bounded cache size."""
        exp_utc = _ensure_utc(expires_at_utc)
        now_utc = datetime.now(UTC)
        if len(self._entries) >= self._max_entries:
            for k in [k for k, v in self._entries.items() if v.expires_at_utc <= now_utc]:
                self._entries.pop(k, None)
        while len(self._entries) >= self._max_entries:
            self._entries.pop(next(iter(self._entries)), None)
        self._entries[normalize_schedule_key(schedule_id, title)] = CachedDeskVerdict(
            is_desk=bool(is_desk), reason=reason, expires_at_utc=exp_utc
        )

    def mark_in_flight(self, key: tuple[int, str]) -> bool:
        if key in self._in_flight:
            return False
        self._in_flight.add(key)
        return True

    def clear_in_flight(self, key: tuple[int, str]) -> None:
        self._in_flight.discard(key)

    def clear(self) -> None:
        self._entries.clear()
        self._in_flight.clear()


schedule_verdict_cache = ScheduleVerdictCache()
