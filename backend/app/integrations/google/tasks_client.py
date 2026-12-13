"""Google Tasks API v1 async client via httpx.AsyncClient."""

from typing import Any
from urllib.parse import quote

import httpx

GOOGLE_TASKS_API_BASE = "https://tasks.googleapis.com/tasks/v1"


def format_rfc3339_due(due_iso: str | None) -> str | None:
    """Format a date or ISO timestamp as RFC 3339 YYYY-MM-DDT00:00:00.000Z required by Google Tasks."""
    if not due_iso or not due_iso.strip():
        return None
    date_part = due_iso.strip()[:10]
    if len(date_part) == 10 and date_part[4] == "-" and date_part[7] == "-":
        return f"{date_part}T00:00:00.000Z"
    return None


def build_task_body(
    title: str,
    notes: str,
    due_iso: str | None,
    completed: bool,
) -> dict[str, Any]:
    """Construct Google Tasks API v1 resource payload."""
    payload: dict[str, Any] = {
        "title": title,
        "notes": notes or "",
        "status": "completed" if completed else "needsAction",
    }
    formatted_due = format_rfc3339_due(due_iso)
    if formatted_due:
        payload["due"] = formatted_due
    if not completed:
        payload["completed"] = None
    return payload


async def upsert_task(
    token: str,
    tasklist_id: str,
    title: str,
    notes: str,
    due_iso: str | None,
    completed: bool,
    external_id: str | None = None,
) -> tuple[str, str | None]:
    """Create or update a Google Task; falls back to POST if PATCH returns 404/410."""
    encoded_list = quote(tasklist_id.strip() or "@default", safe="")
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    body = build_task_body(title=title, notes=notes, due_iso=due_iso, completed=completed)

    async with httpx.AsyncClient(timeout=12.0) as client:
        if external_id:
            encoded_task = quote(external_id, safe="")
            patch_url = f"{GOOGLE_TASKS_API_BASE}/lists/{encoded_list}/tasks/{encoded_task}"
            resp = await client.patch(patch_url, headers=headers, json=body)
            if resp.status_code in (200, 201):
                data = resp.json()
                return str(data["id"]), data.get("etag")
            if resp.status_code not in (404, 410):
                raise RuntimeError(
                    f"Google Tasks PATCH failed ({resp.status_code}): {resp.text[:200]}"
                )

        post_url = f"{GOOGLE_TASKS_API_BASE}/lists/{encoded_list}/tasks"
        resp = await client.post(post_url, headers=headers, json=body)
        if resp.status_code not in (200, 201):
            raise RuntimeError(
                f"Google Tasks POST failed ({resp.status_code}): {resp.text[:200]}"
            )
        data = resp.json()
        return str(data["id"]), data.get("etag")


async def delete_task(
    token: str,
    tasklist_id: str,
    external_id: str,
) -> bool:
    """Delete a Google Task; treats 404/410 as already deleted."""
    encoded_list = quote(tasklist_id.strip() or "@default", safe="")
    encoded_task = quote(external_id, safe="")
    url = f"{GOOGLE_TASKS_API_BASE}/lists/{encoded_list}/tasks/{encoded_task}"
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(timeout=12.0) as client:
        resp = await client.delete(url, headers=headers)
        if resp.status_code in (200, 204, 404, 410):
            return True
        raise RuntimeError(
            f"Google Tasks DELETE failed ({resp.status_code}): {resp.text[:200]}"
        )


async def list_tasks_incremental(
    token: str,
    tasklist_id: str,
    updated_min: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch all tasks including completed, hidden, and deleted with pagination support."""
    encoded_list = quote(tasklist_id.strip() or "@default", safe="")
    url = f"{GOOGLE_TASKS_API_BASE}/lists/{encoded_list}/tasks"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    base_params: dict[str, str] = {
        "maxResults": "100",
        "showCompleted": "true",
        "showHidden": "true",
        "showDeleted": "true",
    }
    if updated_min and updated_min.strip():
        base_params["updatedMin"] = updated_min.strip()

    all_tasks: list[dict[str, Any]] = []
    page_token: str | None = None

    async with httpx.AsyncClient(timeout=15.0) as client:
        while True:
            params = dict(base_params)
            if page_token:
                params["pageToken"] = page_token

            resp = await client.get(url, headers=headers, params=params)
            if resp.status_code != 200:
                raise RuntimeError(
                    f"Google Tasks list failed ({resp.status_code}): {resp.text[:200]}"
                )

            data = resp.json()
            items = data.get("items", [])
            if isinstance(items, list):
                all_tasks.extend(items)

            page_token = data.get("nextPageToken")
            if not page_token:
                break

    return all_tasks
