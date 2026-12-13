"""Google Calendar API v3 async client via httpx.AsyncClient."""

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from app.scheduler.schemas import ScheduleItemResponse

GOOGLE_CALENDAR_API_BASE = "https://www.googleapis.com/calendar/v3"


class SyncTokenExpiredError(Exception):
    """Raised when Google Calendar returns 410 Gone for an expired syncToken."""


def _parse_local_datetime(dt_str: str | None, timezone_str: str) -> datetime:
    """Parse an ISO timestamp string, defaulting to now or attaching the user's IANA timezone."""
    try:
        tz = ZoneInfo(timezone_str.strip() or "Asia/Taipei")
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        tz = UTC  # type: ignore[assignment]

    if not dt_str or not dt_str.strip():
        return datetime.now(tz).replace(microsecond=0)

    cleaned = dt_str.strip().replace(" ", "T")
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return datetime.now(tz).replace(microsecond=0)

    if dt.tzinfo is None:
        return dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def build_calendar_event_body(
    item: ScheduleItemResponse,
    timezone_str: str,
) -> dict[str, Any]:
    """Build Google Calendar API v3 event payload with IANA timeZone and 60m default duration."""
    clean_tz = timezone_str.strip() or "Asia/Taipei"
    start_dt = _parse_local_datetime(item.start_at or item.remind_at, clean_tz)
    if item.end_at and item.end_at.strip():
        end_dt = _parse_local_datetime(item.end_at, clean_tz)
        if end_dt <= start_dt:
            end_dt = start_dt + timedelta(minutes=60)
    else:
        end_dt = start_dt + timedelta(minutes=60)

    return {
        "summary": item.title,
        "description": item.description or "",
        "start": {
            "dateTime": start_dt.isoformat(timespec="seconds"),
            "timeZone": clean_tz,
        },
        "end": {
            "dateTime": end_dt.isoformat(timespec="seconds"),
            "timeZone": clean_tz,
        },
    }


async def upsert_event(
    token: str,
    calendar_id: str,
    item: ScheduleItemResponse,
    timezone_str: str,
    external_id: str | None = None,
) -> tuple[str, str | None]:
    """Create or update a Google Calendar event; falls back to POST if PUT returns 404/410."""
    encoded_cal = quote(calendar_id.strip() or "primary", safe="")
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    body = build_calendar_event_body(item, timezone_str)

    async with httpx.AsyncClient(timeout=12.0) as client:
        if external_id:
            encoded_ev = quote(external_id, safe="")
            put_url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/{encoded_cal}/events/{encoded_ev}"
            resp = await client.put(put_url, headers=headers, json=body)
            if resp.status_code in (200, 201):
                data = resp.json()
                return str(data["id"]), data.get("etag")
            if resp.status_code not in (404, 410):
                raise RuntimeError(
                    f"Google Calendar PUT failed ({resp.status_code}): {resp.text[:200]}"
                )

        post_url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/{encoded_cal}/events"
        resp = await client.post(post_url, headers=headers, json=body)
        if resp.status_code not in (200, 201):
            raise RuntimeError(
                f"Google Calendar POST failed ({resp.status_code}): {resp.text[:200]}"
            )
        data = resp.json()
        return str(data["id"]), data.get("etag")


async def delete_event(
    token: str,
    calendar_id: str,
    external_id: str,
) -> bool:
    """Delete a Google Calendar event; treats 404/410 as already deleted."""
    encoded_cal = quote(calendar_id.strip() or "primary", safe="")
    encoded_ev = quote(external_id, safe="")
    url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/{encoded_cal}/events/{encoded_ev}"
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.delete(url, headers=headers)
        if resp.status_code in (200, 204, 404, 410):
            return True
        raise RuntimeError(
            f"Google Calendar DELETE failed ({resp.status_code}): {resp.text[:200]}"
        )


async def list_events_incremental(
    token: str,
    calendar_id: str,
    sync_token: str | None = None,
    time_min: str | None = None,
    time_max: str | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Fetch incremental or initial events from Google Calendar API v3 with pagination support."""
    encoded_cal = quote(calendar_id.strip() or "primary", safe="")
    url = f"{GOOGLE_CALENDAR_API_BASE}/calendars/{encoded_cal}/events"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    base_params: dict[str, str] = {
        "maxResults": "250",
    }
    if sync_token and sync_token.strip():
        base_params["syncToken"] = sync_token.strip()
    else:
        base_params["singleEvents"] = "true"
        if time_min:
            base_params["timeMin"] = time_min
        if time_max:
            base_params["timeMax"] = time_max

    all_items: list[dict[str, Any]] = []
    next_page_token: str | None = None
    next_sync_token: str | None = None

    async with httpx.AsyncClient(timeout=15.0) as client:
        while True:
            params = dict(base_params)
            if next_page_token:
                params["pageToken"] = next_page_token

            resp = await client.get(url, headers=headers, params=params)
            if resp.status_code == 410:
                raise SyncTokenExpiredError("Google Calendar syncToken expired (HTTP 410 Gone)")
            if resp.status_code != 200:
                raise RuntimeError(
                    f"Google Calendar list failed ({resp.status_code}): {resp.text[:200]}"
                )

            data = resp.json()
            items = data.get("items", [])
            if isinstance(items, list):
                all_items.extend(items)

            next_page_token = data.get("nextPageToken")
            next_sync_token = data.get("nextSyncToken") or next_sync_token
            if not next_page_token:
                break

    return all_items, next_sync_token
