"""REST CRUD endpoints for dynamic public interest seeds (strictly core/ & web_radar/)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.core.database import get_db_connection
from app.web_radar.config import WebRadarRuntimeConfig, get_web_radar_config
from app.web_radar.interests import (
    count_shares_last_7_days,
    delete_interest_seed,
    list_interest_seeds,
    list_recent_shared_topics,
    record_interest_signal,
    update_interest_seed,
)
from app.web_radar.schemas import (
    InterestSeedCreateRequest,
    InterestSeedResponse,
    InterestSeedsOverviewResponse,
    InterestSeedUpdateRequest,
    SharedTopicResponse,
)

router = APIRouter(prefix="/api/v1/web-radar", tags=["web-radar"])


async def _get_db() -> AsyncIterator[aiosqlite.Connection]:
    async with get_db_connection() as db:
        yield db


DB_DEP = Depends(_get_db)


@router.get("/interests", response_model=InterestSeedsOverviewResponse)
async def get_interest_seeds_overview(db: aiosqlite.Connection = DB_DEP) -> InterestSeedsOverviewResponse:
    """List transparent interest seeds, recent shared topics, and 7-day share quota usage."""
    cfg = await get_web_radar_config(db, include_secret=True)
    assert isinstance(cfg, WebRadarRuntimeConfig)
    seeds = await list_interest_seeds(db, include_muted=True, limit=50)
    recent = await list_recent_shared_topics(db, limit=10)
    shares_7d = await count_shares_last_7_days(db)
    return InterestSeedsOverviewResponse(
        seeds=[InterestSeedResponse(**s) for s in seeds],
        recent_shares=[SharedTopicResponse(**{k: v for k, v in r.items() if k != "url_hash"}) for r in recent],
        shares_last_7_days=shares_7d,
        weekly_share_cap=cfg.weekly_share_cap,
    )


@router.post("/interests", response_model=InterestSeedResponse, status_code=status.HTTP_201_CREATED)
async def create_interest_seed(
    payload: InterestSeedCreateRequest,
    db: aiosqlite.Connection = DB_DEP,
) -> InterestSeedResponse:
    """Manually add a user-explicit public interest topic (ready immediately at score 8.0)."""
    try:
        created = await record_interest_signal(
            db,
            topic=payload.topic,
            source_hint=payload.source_hint,
            source="user_explicit",
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if created is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="無法新增此興趣主題。")
    return InterestSeedResponse(**created)


@router.patch("/interests/{seed_id}", response_model=InterestSeedResponse)
async def patch_interest_seed(
    seed_id: int,
    payload: InterestSeedUpdateRequest,
    db: aiosqlite.Connection = DB_DEP,
) -> InterestSeedResponse:
    """Toggle mute, tune affinity score, or clear cooldown on an interest seed."""
    updated = await update_interest_seed(
        db,
        seed_id,
        muted=payload.muted,
        affinity_score=payload.affinity_score,
        clear_cooldown=payload.clear_cooldown,
    )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interest seed not found")
    return InterestSeedResponse(**updated)


@router.delete("/interests/{seed_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_interest_seed(seed_id: int, db: aiosqlite.Connection = DB_DEP) -> Response:
    """Delete an interest seed by ID."""
    deleted = await delete_interest_seed(db, seed_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interest seed not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
