"""SQLite IDLE context loader for HoloCubic (upcoming schedule filter + pending notification count)."""

import sqlite3
from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import get_settings
from app.core.database import get_db_connection
from app.cubic_gateway.state_machine import FALLBACK_OFFSETS


def resolve_local_tz(tz_name: str) -> ZoneInfo | timezone:
    """Resolve an IANA timezone name with safe static offset fallback."""
    clean = (tz_name or "Asia/Taipei").strip() or "Asia/Taipei"
    try:
        return ZoneInfo(clean)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return timezone(timedelta(hours=FALLBACK_OFFSETS.get(clean, 8)))


def _parse_iso_to_utc(raw: str, local_tz: ZoneInfo | timezone) -> datetime | None:
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00").replace(" ", "T"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=local_tz)
        return dt.astimezone(UTC)
    except ValueError:
        return None


def is_upcoming_schedule(
    start_at: str | None,
    end_at: str | None,
    remind_at: str | None,
    now_utc: datetime,
    local_tz: ZoneInfo | timezone,
) -> tuple[bool, datetime]:
    """Return (is_upcoming, sort_key_utc), strictly excluding already-ended schedules/reminders."""
    today_local = now_utc.astimezone(local_tz).date().isoformat()
    primary = (start_at or remind_at or "").strip()
    end_str = (end_at or "").strip()
    if not primary and not end_str:
        return False, now_utc

    if len(primary) == 10 and primary[4:5] == "-" and primary[7:8] == "-":
        is_future = (end_str > today_local) if (end_str and len(end_str) == 10) else (primary >= today_local)
        try:
            sort_dt = datetime.fromisoformat(f"{primary}T00:00:00").replace(tzinfo=local_tz).astimezone(UTC)
        except ValueError:
            sort_dt = now_utc
        return is_future, sort_dt

    eff_end_str = end_str or primary
    eff_end_utc = _parse_iso_to_utc(eff_end_str, local_tz)
    sort_utc = _parse_iso_to_utc(primary, local_tz) or eff_end_utc or now_utc
    if eff_end_utc is None:
        return False, sort_utc
    return eff_end_utc >= now_utc, sort_utc


async def fetch_idle_context(now_utc: datetime | None = None) -> tuple[str, str, int] | None:
    """Query SQLite directly for (timezone_name, next_event_text, unread_count)."""
    cur_now = now_utc or datetime.now(UTC)
    if cur_now.tzinfo is None:
        cur_now = cur_now.replace(tzinfo=UTC)
    now_iso_utc = cur_now.strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        async with get_db_connection() as db:
            tz_cur = await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")
            tz_row = await tz_cur.fetchone()
            tz_name = str(tz_row["value"]).strip() if tz_row and tz_row["value"] else get_settings().wasat_timezone
            local_tz = resolve_local_tz(tz_name)

            ev_cur = await db.execute(
                """
                SELECT title, start_at, end_at, remind_at
                FROM schedule_items
                WHERE status = 'pending'
                  AND kind IN ('schedule', 'reminder')
                  AND COALESCE(start_at, remind_at) IS NOT NULL
                ORDER BY COALESCE(start_at, remind_at, created_at) ASC
                LIMIT 50
                """
            )
            upcoming: list[tuple[datetime, str, str]] = []
            for r in await ev_cur.fetchall():
                is_up, sort_dt = is_upcoming_schedule(
                    r["start_at"], r["end_at"], r["remind_at"], cur_now, local_tz
                )
                if is_up:
                    ts_str = str(r["start_at"] or r["remind_at"] or "")
                    upcoming.append((sort_dt, ts_str, str(r["title"])))

            if upcoming:
                upcoming.sort(key=lambda item: item[0])
                _, ts_str, title = upcoming[0]
                hm = ts_str[11:16] if len(ts_str) >= 16 else ""
                next_event_text = f"{hm} {title}" if hm else title
            else:
                next_event_text = "今日無後續行程"

            notif_cur = await db.execute(
                """
                SELECT COUNT(*) AS cnt FROM notifications
                WHERE status = 'pending'
                  AND (expires_at IS NULL OR expires_at >= ?)
                """,
                (now_iso_utc,),
            )
            notif_row = await notif_cur.fetchone()
            unread_count = int(notif_row["cnt"]) if notif_row else 0
            return tz_name, next_event_text, unread_count
    except (sqlite3.Error, OSError):
        return None
