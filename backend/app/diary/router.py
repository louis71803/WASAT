"""FastAPI router for personal diary and notes."""

from typing import Annotated

import aiosqlite
from app.core.database import get_db
from app.diary.feedback import generate_diary_feedback
from app.diary.schemas import (
    DiaryEntryCreate,
    DiaryEntryResponse,
    DiaryEntryUpdate,
    MonthlyDiarySummary,
)
from app.diary.service import (
    create_diary_entry,
    delete_diary_entry,
    get_diary_entry,
    get_monthly_diary_summary,
    list_diary_entries,
    update_diary_entry,
)
from fastapi import APIRouter, Depends, HTTPException, Query, status

router = APIRouter(prefix="/api/v1/diary", tags=["diary"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("", response_model=list[DiaryEntryResponse])
async def get_diary_entries(
    db: DbConn,
    month: Annotated[str | None, Query(description="Filter by YYYY-MM")] = None,
    q: Annotated[str | None, Query(description="Search keyword in content and title")] = None,
    mood: Annotated[str | None, Query(description="Filter by mood tag")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[DiaryEntryResponse]:
    """List or search diary entries."""
    return await list_diary_entries(db, month=month, q=q, mood=mood, limit=limit)


@router.post("", response_model=DiaryEntryResponse, status_code=status.HTTP_201_CREATED)
async def post_diary_entry(
    payload: DiaryEntryCreate,
    db: DbConn,
) -> DiaryEntryResponse:
    """Create a new diary entry and optionally generate standalone margin feedback."""
    created = await create_diary_entry(db, payload)
    if payload.request_feedback and payload.source != "auto_digest":
        await generate_diary_feedback(db, created.id)
        refreshed = await get_diary_entry(db, created.id)
        if refreshed is not None:
            return refreshed
    return created


@router.get("/summary/{month}", response_model=MonthlyDiarySummary)
async def get_diary_month_summary(
    month: str,
    db: DbConn,
) -> MonthlyDiarySummary:
    """Get aggregated statistics and highlights for a given month (YYYY-MM)."""
    return await get_monthly_diary_summary(db, month)


@router.get("/{entry_id}", response_model=DiaryEntryResponse)
async def get_single_diary_entry(
    entry_id: int,
    db: DbConn,
) -> DiaryEntryResponse:
    """Fetch single diary entry by ID."""
    entry = await get_diary_entry(db, entry_id)
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diary entry not found")
    return entry


@router.patch("/{entry_id}", response_model=DiaryEntryResponse)
async def patch_diary_entry(
    entry_id: int,
    payload: DiaryEntryUpdate,
    db: DbConn,
) -> DiaryEntryResponse:
    """Update an existing diary entry and optionally refresh standalone margin feedback."""
    updated = await update_diary_entry(db, entry_id, payload)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diary entry not found")
    if payload.request_feedback and updated.source != "auto_digest":
        await generate_diary_feedback(db, entry_id)
        refreshed = await get_diary_entry(db, entry_id)
        if refreshed is not None:
            return refreshed
    return updated


@router.post("/{entry_id}/feedback", response_model=DiaryEntryResponse)
async def post_diary_feedback(
    entry_id: int,
    db: DbConn,
) -> DiaryEntryResponse:
    """Generate or refresh standalone in-character margin feedback without altering diary text."""
    existing = await get_diary_entry(db, entry_id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diary entry not found")
    await generate_diary_feedback(db, entry_id)
    refreshed = await get_diary_entry(db, entry_id)
    return refreshed or existing


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_single_diary_entry(
    entry_id: int,
    db: DbConn,
) -> None:
    """Delete a diary entry."""
    success = await delete_diary_entry(db, entry_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diary entry not found")
