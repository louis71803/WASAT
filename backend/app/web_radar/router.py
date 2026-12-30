"""REST endpoints for W.A.S.A.T. Web Radar configuration and connectivity testing."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator

import aiosqlite
from fastapi import APIRouter, Depends

from app.core.database import get_db_connection
from app.web_radar.config import (
    WebRadarRuntimeConfig,
    get_web_radar_config,
    is_masked_placeholder,
    parse_custom_rss_urls,
    update_web_radar_config,
)
from app.web_radar.providers import perform_web_search
from app.web_radar.schemas import (
    WebRadarConfigResponse,
    WebRadarConfigUpdate,
    WebRadarTestRequest,
    WebRadarTestResponse,
)

router = APIRouter(prefix="/api/v1/web-radar", tags=["web-radar"])


async def _get_db() -> AsyncIterator[aiosqlite.Connection]:
    async with get_db_connection() as db:
        yield db


DB_DEP = Depends(_get_db)


@router.get("/config", response_model=WebRadarConfigResponse)
async def read_web_radar_config(db: aiosqlite.Connection = DB_DEP) -> WebRadarConfigResponse:
    """Return current Web Radar configuration with API key safely masked."""
    cfg = await get_web_radar_config(db, include_secret=False)
    assert isinstance(cfg, WebRadarConfigResponse)
    return cfg


@router.put("/config", response_model=WebRadarConfigResponse)
async def save_web_radar_config(
    payload: WebRadarConfigUpdate,
    db: aiosqlite.Connection = DB_DEP,
) -> WebRadarConfigResponse:
    """Persist Web Radar configuration (encrypted API key preserved on blank/masked values)."""
    return await update_web_radar_config(db, payload)


@router.post("/test", response_model=WebRadarTestResponse)
async def test_web_radar_search(
    payload: WebRadarTestRequest | None = None,
    db: aiosqlite.Connection = DB_DEP,
) -> WebRadarTestResponse:
    """Run a lightweight search connectivity probe supporting unsaved form overrides."""
    req = payload or WebRadarTestRequest()
    stored = await get_web_radar_config(db, include_secret=True)
    assert isinstance(stored, WebRadarRuntimeConfig)

    eff_provider = req.provider or stored.provider
    eff_key = stored.api_key
    if req.api_key is not None and not is_masked_placeholder(req.api_key):
        eff_key = req.api_key.strip()
    eff_searxng = req.searxng_url.strip() if req.searxng_url is not None else stored.searxng_url
    eff_rss = tuple(parse_custom_rss_urls(req.custom_rss_urls)) if req.custom_rss_urls is not None else stored.custom_rss_urls

    override_cfg = WebRadarRuntimeConfig(
        enabled=True,
        provider=eff_provider,
        api_key=eff_key,
        searxng_url=eff_searxng,
        custom_rss_urls=eff_rss,
        firewall_blocked_count=stored.firewall_blocked_count,
    )
    query = (req.query or "").strip() or "台灣科技新聞"
    started = time.perf_counter()
    try:
        execution = await perform_web_search(db, query, limit=3, override_cfg=override_cfg)
        latency_ms = int((time.perf_counter() - started) * 1000)
        count = len(execution.results)
        sample = execution.results[0].title[:80] if execution.results else ""
        msg = execution.note or (f"連線成功，找到 {count} 筆結果。" if count else "連線成功，但本次關鍵字無回傳結果。")
        return WebRadarTestResponse(
            ok=True,
            provider=execution.provider_used,
            result_count=count,
            latency_ms=latency_ms,
            sample_title=sample,
            message=msg,
        )
    except Exception as exc:  # noqa: BLE001 — return clean diagnostic payload
        latency_ms = int((time.perf_counter() - started) * 1000)
        return WebRadarTestResponse(
            ok=False,
            provider=eff_provider,
            result_count=0,
            latency_ms=latency_ms,
            sample_title="",
            message=f"搜尋連線失敗：{exc}",
        )
