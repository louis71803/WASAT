"""FastAPI router for /api/v1/stickers (config, catalog CRUD, raw upload, file serving)."""

from __future__ import annotations

from typing import Annotated

import aiosqlite
from fastapi import (
    APIRouter,
    Body,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
)
from fastapi.responses import FileResponse

from app.core.database import get_db
from app.stickers.catalog import (
    delete_sticker,
    get_sticker_by_id,
    list_stickers,
    resolve_collected_sticker_path,
    save_uploaded_sticker,
    sync_static_sticker_dirs,
    update_sticker,
)
from app.stickers.config import get_sticker_config, update_sticker_config
from app.stickers.online_gif import test_online_gif_connection
from app.stickers.schemas import (
    StickerAssetItem,
    StickerConfigResponse,
    StickerConfigUpdate,
    StickerListResponse,
    StickerOnlineTestRequest,
    StickerOnlineTestResponse,
    StickerPatchRequest,
)

router = APIRouter(prefix="/api/v1/stickers", tags=["stickers"])


DbDep = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("/config", response_model=StickerConfigResponse)
async def api_get_sticker_config(db: DbDep) -> StickerConfigResponse:
    """Return masked sticker & meme interaction settings plus current EMA tier."""
    cfg = await get_sticker_config(db, include_secret=False)
    assert isinstance(cfg, StickerConfigResponse)
    return cfg


@router.put("/config", response_model=StickerConfigResponse)
async def api_update_sticker_config(
    payload: StickerConfigUpdate,
    db: DbDep,
) -> StickerConfigResponse:
    """Update sticker interaction settings, online provider, and 3-tier content filter."""
    return await update_sticker_config(db, payload)


@router.post("/test-online", response_model=StickerOnlineTestResponse)
async def api_test_online_gif(
    db: DbDep,
    payload: Annotated[StickerOnlineTestRequest | None, Body()] = None,
) -> StickerOnlineTestResponse:
    """Test GIPHY/Klipy connectivity with unsaved form values or saved runtime settings."""
    req = payload or StickerOnlineTestRequest()
    return await test_online_gif_connection(
        db,
        provider=req.provider,
        api_key=req.api_key,
        content_filter=req.content_filter,
        query=req.query,
    )


@router.get("", response_model=StickerListResponse)
async def api_list_stickers(
    db: DbDep,
    source: Annotated[str | None, Query()] = None,
    enabled_only: Annotated[bool, Query()] = False,
) -> StickerListResponse:
    """Sync static official/custom folders and return sticker catalog with EMA status."""
    await sync_static_sticker_dirs(db)
    stickers = await list_stickers(db, source=source, enabled_only=enabled_only)
    cfg = await get_sticker_config(db, include_secret=False)
    assert isinstance(cfg, StickerConfigResponse)
    return StickerListResponse(
        stickers=stickers,
        ema=cfg.user_ema,
        turns_since_last=cfg.turns_since_last,
        effective_tier=cfg.effective_tier,
    )


@router.post("/upload", response_model=StickerAssetItem)
async def api_upload_sticker(
    file: Annotated[UploadFile, File(...)],
    db: DbDep,
    tags: Annotated[str, Form()] = "",
    moods: Annotated[str, Form()] = "",
) -> StickerAssetItem:
    """Upload a personal sticker/meme directly into `collected` (original quality, zero censorship)."""
    raw_bytes = await file.read()
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    mood_list = [m.strip() for m in moods.split(",") if m.strip()]
    try:
        return await save_uploaded_sticker(
            db,
            filename=file.filename or "sticker.webp",
            raw_bytes=raw_bytes,
            content_type=file.content_type,
            tags=tag_list,
            moods=mood_list,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/{sticker_id}", response_model=StickerAssetItem)
async def api_patch_sticker(
    sticker_id: int,
    payload: StickerPatchRequest,
    db: DbDep,
) -> StickerAssetItem:
    """Edit tags, moods, or enabled flag for a stored sticker."""
    updated = await update_sticker(
        db,
        sticker_id,
        tags=payload.tags,
        moods=payload.moods,
        enabled=payload.enabled,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="找不到指定的貼圖或梗圖。")
    return updated


@router.delete("/{sticker_id}")
async def api_delete_sticker(
    sticker_id: int,
    db: DbDep,
) -> dict[str, bool]:
    """Delete a sticker entry (and unlink its physical file if source == 'collected')."""
    deleted = await delete_sticker(db, sticker_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="找不到指定的貼圖或梗圖。")
    return {"deleted": True}


@router.get("/{sticker_id}/file")
async def api_get_sticker_file(
    sticker_id: int,
    db: DbDep,
) -> FileResponse:
    """Serve the original image file for a collected sticker safely from `data/stickers/`."""
    item = await get_sticker_by_id(db, sticker_id)
    if item is None or item.source != "collected":
        raise HTTPException(status_code=404, detail="找不到指定的收錄梗圖檔案。")
    disk_path = resolve_collected_sticker_path(item.storage_path)
    if disk_path is None or not disk_path.exists() or not disk_path.is_file():
        raise HTTPException(status_code=404, detail="梗圖實體檔案不存在。")
    return FileResponse(path=disk_path, media_type=item.mime_type, filename=item.filename)
