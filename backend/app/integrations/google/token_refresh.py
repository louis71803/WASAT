"""Token refresh and OAuth token persistence helpers for Google integration."""

from datetime import UTC, datetime, timedelta

import aiosqlite
import httpx

from app.integrations.google.oauth_base import (
    GOOGLE_TOKEN_ENDPOINT,
    GoogleRuntimeConfig,
    get_google_runtime_config,
    upsert_google_setting,
)


def is_expiring_soon(expires_at_str: str, buffer_sec: int = 60) -> bool:
    """Return True if the token expires within buffer_sec seconds."""
    if not expires_at_str:
        return True
    try:
        dt = datetime.fromisoformat(expires_at_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return datetime.now(UTC) + timedelta(seconds=buffer_sec) >= dt
    except ValueError:
        return True


async def request_token_refresh(
    client: httpx.AsyncClient,
    rt: GoogleRuntimeConfig,
) -> tuple[str, str, int]:
    """Execute refresh_token POST against Google OAuth token endpoint."""
    resp = await client.post(
        GOOGLE_TOKEN_ENDPOINT,
        data={
            "client_id": rt.client_id.strip(),
            "client_secret": rt.client_secret.strip(),
            "refresh_token": rt.refresh_token.strip(),
            "grant_type": "refresh_token",
        },
    )
    if resp.status_code != 200:
        if resp.status_code == 401 or "invalid_client" in resp.text:
            hint = "Google OAuth 用戶端驗證失敗 (invalid_client)，請確認 Client Secret 未填錯並重新輸入儲存。"
        elif "invalid_grant" in resp.text:
            hint = "Refresh Token 已失效（若 GCP 處於 Testing 模式，憑證每 7 天會過期），請重新連結 Google 帳號。"
        else:
            hint = f"Google Token 更新失敗 ({resp.status_code})：{resp.text[:160]}"
        raise RuntimeError(hint)

    data = resp.json()
    new_access = str(data.get("access_token", "")).strip()
    if not new_access:
        raise RuntimeError("Google Refresh 回應缺少 access_token。")
    new_refresh = str(data.get("refresh_token", "")).strip()
    expires_in = int(data.get("expires_in", 3600) or 3600)
    return new_access, new_refresh, expires_in


async def get_valid_access_token(db: aiosqlite.Connection) -> str | None:
    """Return a valid Google OAuth access token, refreshing automatically if expiring within 60s."""
    rt = await get_google_runtime_config(db)
    if not rt.access_token and not rt.refresh_token:
        return None
    if rt.access_token and not is_expiring_soon(rt.token_expires_at, buffer_sec=60):
        return rt.access_token

    if not rt.refresh_token or not rt.client_id or not rt.client_secret:
        await upsert_google_setting(
            db, "google_last_error", "Google OAuth Token 已過期且缺乏 Refresh Token，請重新連結帳號。"
        )
        await db.commit()
        return None

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            new_access, new_refresh, expires_in = await request_token_refresh(client, rt)
    except (httpx.HTTPError, RuntimeError) as exc:
        await upsert_google_setting(db, "google_last_error", f"Refresh Token 錯誤：{exc}")
        await db.commit()
        return None

    expires_iso = (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat()
    await upsert_google_setting(db, "google_access_token", new_access, is_secret=True)
    if new_refresh:
        await upsert_google_setting(db, "google_refresh_token", new_refresh, is_secret=True)
    await upsert_google_setting(db, "google_token_expires_at", expires_iso)
    await upsert_google_setting(db, "google_last_error", "")
    await db.commit()
    return new_access
