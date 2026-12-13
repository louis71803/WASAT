"""FastAPI router for /api/v1/integrations/google endpoints (zero HTML, 302 OAuth callback)."""

from typing import Annotated
from urllib.parse import quote

import aiosqlite
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse

from app.core.database import get_db
from app.integrations.google.oauth import (
    build_authorize_url,
    disconnect_google,
    exchange_code_for_tokens,
    get_google_status,
    update_google_config,
    upsert_google_setting,
)
from app.integrations.google.scheduler import reload_google_pull_scheduler
from app.integrations.google.schemas import (
    GoogleAuthorizeUrlResponse,
    GoogleConfigUpdate,
    GoogleStatusResponse,
    GoogleSyncNowResponse,
)
from app.integrations.google.sync_service import sync_all_now

router = APIRouter(prefix="/api/v1/integrations/google", tags=["integrations-google"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/status", response_model=GoogleStatusResponse)
async def read_google_status(db: DbConn) -> GoogleStatusResponse:
    """Return current Google Calendar & Tasks OAuth status and masked configuration."""
    return await get_google_status(db)


@router.put("/config", response_model=GoogleStatusResponse)
async def save_google_config(payload: GoogleConfigUpdate, db: DbConn) -> GoogleStatusResponse:
    """Update Google OAuth Client ID/Secret and sync toggles."""
    res = await update_google_config(db, payload)
    await reload_google_pull_scheduler(db)
    return res


@router.get("/auth-url", response_model=GoogleAuthorizeUrlResponse)
async def get_google_authorize_url(
    redirect_uri: Annotated[str, Query(min_length=1)],
    db: DbConn,
) -> GoogleAuthorizeUrlResponse:
    """Generate the Google OAuth 2.0 consent URL with CSRF state protection."""
    try:
        url, state = await build_authorize_url(db, redirect_uri)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return GoogleAuthorizeUrlResponse(authorize_url=url, state=state)


@router.get("/callback")
async def google_oauth_callback(
    db: DbConn,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """Handle Google OAuth 2.0 callback and redirect (HTTP 302) back to frontend /settings."""
    if error:
        reason = quote(error, safe="")
        await upsert_google_setting(db, "google_last_error", f"Google 授權已取消或拒絕：{error}")
        await db.commit()
        return RedirectResponse(
            url=f"/settings?google_auth=error&reason={reason}",
            status_code=status.HTTP_302_FOUND,
        )

    if not code or not state:
        reason = quote("missing_code_or_state", safe="")
        await upsert_google_setting(db, "google_last_error", "OAuth Callback 缺少 code 或 state 參數。")
        await db.commit()
        return RedirectResponse(
            url=f"/settings?google_auth=error&reason={reason}",
            status_code=status.HTTP_302_FOUND,
        )

    try:
        await exchange_code_for_tokens(db, code=code, state=state)
    except (ValueError, httpx.HTTPError) as exc:
        err_msg = str(exc)
        await upsert_google_setting(db, "google_last_error", err_msg[:300])
        await db.commit()
        reason = quote(err_msg[:120], safe="")
        return RedirectResponse(
            url=f"/settings?google_auth=error&reason={reason}",
            status_code=status.HTTP_302_FOUND,
        )

    return RedirectResponse(
        url="/settings?google_auth=success",
        status_code=status.HTTP_302_FOUND,
    )


@router.post("/disconnect", response_model=GoogleStatusResponse)
async def disconnect_google_account(db: DbConn) -> GoogleStatusResponse:
    """Disconnect Google account and clear stored OAuth tokens."""
    res = await disconnect_google(db)
    await reload_google_pull_scheduler(db)
    return res


@router.post("/sync-now", response_model=GoogleSyncNowResponse)
async def trigger_google_sync_now(
    db: DbConn,
    direction: Annotated[str, Query(pattern="^(both|push|pull)$")] = "both",
) -> GoogleSyncNowResponse:
    """Manually push or pull active schedule items and end_date habits with Google Calendar & Tasks."""
    return await sync_all_now(db, direction=direction)
