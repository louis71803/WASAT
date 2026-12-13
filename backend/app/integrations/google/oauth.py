"""Google OAuth 2.0 flow, CSRF state tracking, Fernet token persistence, and client settings."""

import secrets
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import aiosqlite
import httpx

from app.core.security import mask_secret
from app.integrations.google.oauth_base import (
    GOOGLE_AUTH_ENDPOINT,
    GOOGLE_SCOPES,
    GOOGLE_TOKEN_ENDPOINT,
    GOOGLE_USERINFO_ENDPOINT,
    STATE_TTL_SECONDS,
    GoogleRuntimeConfig,
    get_google_runtime_config,
    is_masked_or_empty,
    upsert_google_setting,
)
from app.integrations.google.schemas import GoogleConfigUpdate, GoogleStatusResponse
from app.integrations.google.token_refresh import get_valid_access_token

_pending_oauth_states: dict[str, tuple[str, float]] = {}


async def get_google_status(db: aiosqlite.Connection) -> GoogleStatusResponse:
    """Return masked Google configuration, connection state, and sync counts."""
    rt = await get_google_runtime_config(db)
    cnt_cur = await db.execute(
        "SELECT COUNT(*) AS cnt FROM external_sync_links WHERE provider IN ('google_calendar', 'google_tasks')"
    )
    cnt_row = await cnt_cur.fetchone()
    linked_count = int(cnt_row["cnt"]) if cnt_row else 0

    return GoogleStatusResponse(
        configured=bool(rt.client_id and rt.client_secret),
        connected=bool(rt.refresh_token or rt.access_token),
        enabled=rt.enabled,
        bidirectional_enabled=rt.bidirectional_enabled,
        pull_interval_minutes=rt.pull_interval_minutes,
        account_email=rt.account_email,
        sync_calendar=rt.sync_calendar,
        sync_tasks=rt.sync_tasks,
        calendar_id=rt.calendar_id,
        tasklist_id=rt.tasklist_id,
        linked_count=linked_count,
        last_synced_at=rt.last_synced_at or None,
        last_pulled_at=rt.tasks_last_pulled_at or None,
        last_error=rt.last_error or None,
        client_id_masked=mask_secret(rt.client_id),
        client_secret_masked=mask_secret(rt.client_secret),
    )


async def update_google_config(
    db: aiosqlite.Connection,
    payload: GoogleConfigUpdate,
) -> GoogleStatusResponse:
    """Persist Google OAuth client credentials and sync toggles without overwriting masked values."""
    if payload.enabled is not None:
        await upsert_google_setting(db, "google_enabled", "true" if payload.enabled else "false")
    if payload.bidirectional_enabled is not None:
        await upsert_google_setting(
            db, "google_bidirectional_enabled", "true" if payload.bidirectional_enabled else "false"
        )
    if payload.pull_interval_minutes is not None:
        await upsert_google_setting(
            db, "google_pull_interval_minutes", str(payload.pull_interval_minutes)
        )
    if payload.sync_calendar is not None:
        await upsert_google_setting(
            db, "google_sync_calendar", "true" if payload.sync_calendar else "false"
        )
    if payload.sync_tasks is not None:
        await upsert_google_setting(
            db, "google_sync_tasks", "true" if payload.sync_tasks else "false"
        )
    if payload.calendar_id is not None:
        await upsert_google_setting(db, "google_calendar_id", payload.calendar_id.strip() or "primary")
    if payload.tasklist_id is not None:
        await upsert_google_setting(db, "google_tasklist_id", payload.tasklist_id.strip() or "@default")

    if not is_masked_or_empty(payload.client_id):
        assert payload.client_id is not None
        await upsert_google_setting(
            db, "google_client_id", payload.client_id.strip(), is_secret=False
        )

    if not is_masked_or_empty(payload.client_secret):
        assert payload.client_secret is not None
        await upsert_google_setting(
            db, "google_client_secret", payload.client_secret.strip(), is_secret=True
        )

    await db.commit()
    return await get_google_status(db)


def _prune_expired_states() -> None:
    now_ts = time.time()
    expired = [k for k, (_, exp) in _pending_oauth_states.items() if exp <= now_ts]
    for k in expired:
        _pending_oauth_states.pop(k, None)


def clear_pending_oauth_states() -> None:
    """Clear in-memory CSRF state tokens (used in tests)."""
    _pending_oauth_states.clear()


async def build_authorize_url(db: aiosqlite.Connection, redirect_uri: str) -> tuple[str, str]:
    """Build Google OAuth 2.0 consent URL with offline refresh access and CSRF state."""
    rt = await get_google_runtime_config(db)
    if not rt.client_id or not rt.client_secret:
        raise ValueError("請先設定並儲存 Google Client ID 與 Client Secret。")
    clean_redirect = redirect_uri.strip()
    if not clean_redirect:
        raise ValueError("redirect_uri 不可為空。")

    _prune_expired_states()
    state = secrets.token_urlsafe(24)
    _pending_oauth_states[state] = (clean_redirect, time.time() + STATE_TTL_SECONDS)

    params = {
        "client_id": rt.client_id,
        "redirect_uri": clean_redirect,
        "response_type": "code",
        "scope": GOOGLE_SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}", state


async def exchange_code_for_tokens(
    db: aiosqlite.Connection,
    code: str,
    state: str,
) -> str:
    """Validate CSRF state, exchange authorization code for tokens, and store encrypted credentials."""
    _prune_expired_states()
    entry = _pending_oauth_states.pop(state, None)
    if not entry:
        raise ValueError("Invalid or expired OAuth state.")
    redirect_uri, expires_at = entry
    if expires_at <= time.time():
        raise ValueError("OAuth state expired.")

    rt = await get_google_runtime_config(db)
    client_id = rt.client_id.strip()
    client_secret = rt.client_secret.strip()
    if not client_id or not client_secret:
        raise ValueError("Google Client ID 或 Client Secret 尚未設定。")

    async with httpx.AsyncClient(timeout=12.0) as client:
        token_resp = await client.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            if token_resp.status_code == 401 or "invalid_client" in token_resp.text:
                raise ValueError(
                    "Google OAuth 驗證失敗 (invalid_client)：請確認 Client ID 與 Client Secret 未填錯或含空白，並重新輸入儲存。"
                )
            raise ValueError(f"Token exchange failed ({token_resp.status_code}): {token_resp.text[:200]}")

        token_data = token_resp.json()
        access_token = str(token_data.get("access_token", "")).strip()
        if not access_token:
            raise ValueError("Google OAuth response missing access_token.")

        refresh_token = str(token_data.get("refresh_token", "")).strip()
        expires_in = int(token_data.get("expires_in", 3600) or 3600)
        expires_iso = (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat()

        email = rt.account_email
        user_resp = await client.get(
            GOOGLE_USERINFO_ENDPOINT,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_resp.status_code == 200:
            email = str(user_resp.json().get("email", "")).strip() or email

    await upsert_google_setting(db, "google_access_token", access_token, is_secret=True)
    if refresh_token:
        await upsert_google_setting(db, "google_refresh_token", refresh_token, is_secret=True)
    await upsert_google_setting(db, "google_token_expires_at", expires_iso)
    await upsert_google_setting(db, "google_account_email", email)
    await upsert_google_setting(db, "google_enabled", "true")
    await upsert_google_setting(db, "google_last_error", "")
    await db.commit()
    return email


async def disconnect_google(db: aiosqlite.Connection) -> GoogleStatusResponse:
    """Clear stored OAuth tokens and account email while preserving client_id/client_secret."""
    for key in (
        "google_access_token",
        "google_refresh_token",
        "google_token_expires_at",
        "google_account_email",
        "google_last_error",
        "google_calendar_sync_token",
        "google_tasks_last_pulled_at",
    ):
        await upsert_google_setting(db, key, "", is_secret=False)
    await upsert_google_setting(db, "google_enabled", "false")
    await db.commit()
    return await get_google_status(db)


__all__ = [
    "GOOGLE_AUTH_ENDPOINT",
    "GOOGLE_SCOPES",
    "GOOGLE_TOKEN_ENDPOINT",
    "GOOGLE_USERINFO_ENDPOINT",
    "GoogleRuntimeConfig",
    "build_authorize_url",
    "clear_pending_oauth_states",
    "disconnect_google",
    "exchange_code_for_tokens",
    "get_google_runtime_config",
    "get_google_status",
    "get_valid_access_token",
    "update_google_config",
    "upsert_google_setting",
]
