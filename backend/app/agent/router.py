"""FastAPI router for /api/v1/agent/* (SSE chat, conversations, personas, memory)."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.agent.attachments import validate_attachment_ids_for_turn
from app.agent.conversations import (
    delete_conversation,
    get_conversation_detail,
    list_conversations,
    update_conversation,
)
from app.agent.daily_rotation import (
    get_active_daily_conversation,
    rotate_daily_conversation,
)
from app.agent.loop import (
    run_agent_chat_sync,
    stream_agent_chat,
)
from app.agent.memory import (
    delete_profile_fact,
    list_profile_facts,
    search_conversation_memory,
    update_profile_fact,
    upsert_profile_fact,
)
from app.agent.persona import (
    create_persona,
    delete_persona,
    list_personas,
    update_persona,
)
from app.agent.persona_presets import import_official_twins_presets
from app.agent.reply_context import prepend_reply_prefix, resolve_web_reply_prefix
from app.agent.schemas import (
    MAX_USER_MESSAGE_CHARS,
    ChatRequest,
    ChatResponse,
    ConversationDetailResponse,
    ConversationPatchRequest,
    ConversationSummary,
    MemorySearchHit,
    OfficialTwinsImportResponse,
    PersonaCreateRequest,
    PersonaResponse,
    PersonaUpdateRequest,
    ProfileFactResponse,
    ProfileFactUpdateRequest,
    ProfileFactUpsertRequest,
)
from app.core.database import get_db

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.post("/chat", response_model=ChatResponse)
async def chat_with_agent(
    payload: ChatRequest,
    db: DbConn,
) -> StreamingResponse | ChatResponse:
    """Chat with the Agent via SSE stream (default) or JSON response (stream=False)."""
    if len(payload.message) > MAX_USER_MESSAGE_CHARS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"單則訊息長度上限為 {MAX_USER_MESSAGE_CHARS:,} 字（目前已輸入 {len(payload.message):,} 字），"
                "請分段傳送或改以檔案附件上傳。"
            ),
        )
    if payload.attachment_ids:
        try:
            await validate_attachment_ids_for_turn(db, payload.attachment_ids)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    reply_prefix = await resolve_web_reply_prefix(
        db,
        conversation_id=payload.conversation_id,
        reply_to_message_id=payload.reply_to_message_id,
        reply_to_snippet=payload.reply_to_snippet,
    )
    effective_message = prepend_reply_prefix(payload.message, reply_prefix)
    if payload.stream:
        return StreamingResponse(
            stream_agent_chat(
                db,
                user_message=effective_message,
                conversation_id=payload.conversation_id,
                channel=payload.channel,
                attachment_ids=payload.attachment_ids,
            ),
            media_type="text/event-stream",
        )
    return await run_agent_chat_sync(
        db,
        user_message=effective_message,
        conversation_id=payload.conversation_id,
        channel=payload.channel,
        attachment_ids=payload.attachment_ids,
    )


@router.get("/conversations", response_model=list[ConversationSummary])
async def read_conversations(
    db: DbConn,
    include_archived: Annotated[bool, Query()] = False,
) -> list[ConversationSummary]:
    """List conversation threads (excludes archived by default)."""
    return await list_conversations(db, include_archived=include_archived)


@router.get("/conversations/daily", response_model=ConversationSummary | None)
async def read_daily_conversation(
    db: DbConn,
    persona_id: Annotated[int | None, Query()] = None,
) -> ConversationSummary | None:
    """Return today's active main conversation for the active (or specified) persona."""
    return await get_active_daily_conversation(db, create_if_missing=False, persona_id=persona_id)


@router.post("/conversations/daily/rotate", response_model=ConversationSummary)
async def rotate_daily_conversation_endpoint(
    db: DbConn,
    persona_id: Annotated[int | None, Query()] = None,
) -> ConversationSummary:
    """Archive active main/discord threads for the active (or specified) persona and open a fresh one."""
    return await rotate_daily_conversation(db, persona_id=persona_id)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def read_conversation_detail(
    conversation_id: int,
    db: DbConn,
) -> ConversationDetailResponse:
    """Get a single conversation thread and its messages."""
    detail = await get_conversation_detail(db, conversation_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return detail


@router.patch("/conversations/{conversation_id}", response_model=ConversationSummary)
async def patch_conversation_endpoint(
    conversation_id: int,
    payload: ConversationPatchRequest,
    db: DbConn,
) -> ConversationSummary:
    """Hide/unhide (is_archived) or rename a conversation thread."""
    updated = await update_conversation(db, conversation_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return updated


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_conversation_endpoint(
    conversation_id: int,
    db: DbConn,
) -> None:
    """Delete a conversation while preserving L1 user_profile_facts."""
    deleted = await delete_conversation(db, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")


@router.get("/personas", response_model=list[PersonaResponse])
async def read_personas(db: DbConn) -> list[PersonaResponse]:
    """List all Agent persona presets."""
    return await list_personas(db)


@router.post("/personas", response_model=PersonaResponse, status_code=status.HTTP_201_CREATED)
async def add_persona(payload: PersonaCreateRequest, db: DbConn) -> PersonaResponse:
    """Create a custom Agent persona preset."""
    return await create_persona(db, payload)


@router.post("/personas/presets/official-twins", response_model=OfficialTwinsImportResponse)
async def import_official_twins_endpoint(db: DbConn) -> OfficialTwinsImportResponse:
    """Idempotently import official Castor & Pollux personas without altering active persona."""
    return await import_official_twins_presets(db)


@router.put("/personas/{persona_id}", response_model=PersonaResponse)
async def save_persona(
    persona_id: int,
    payload: PersonaUpdateRequest,
    db: DbConn,
) -> PersonaResponse:
    """Update a persona preset or set it as active."""
    updated = await update_persona(db, persona_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Persona not found")
    return updated


@router.delete("/personas/{persona_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_persona(persona_id: int, db: DbConn) -> None:
    """Delete a persona preset (forbids deleting the last remaining persona)."""
    try:
        deleted = await delete_persona(db, persona_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Persona not found")


@router.get("/memory/profile", response_model=list[ProfileFactResponse])
async def read_memory_profile(db: DbConn) -> list[ProfileFactResponse]:
    """List L1 verified user profile facts."""
    return await list_profile_facts(db)


@router.post("/memory/profile", response_model=ProfileFactResponse)
async def save_memory_profile_fact(
    payload: ProfileFactUpsertRequest,
    db: DbConn,
) -> ProfileFactResponse:
    """Upsert an L1 user profile fact (retaining previous_value history)."""
    return await upsert_profile_fact(db, payload)


@router.patch("/memory/profile/{fact_id}", response_model=ProfileFactResponse)
async def patch_memory_profile_fact(
    fact_id: int,
    payload: ProfileFactUpdateRequest,
    db: DbConn,
) -> ProfileFactResponse:
    """Update an existing L1 user profile fact and preserve previous_value."""
    updated = await update_profile_fact(db, fact_id, payload.fact_value, payload.category)
    if not updated:
        raise HTTPException(status_code=404, detail="Profile fact not found")
    return updated


@router.delete("/memory/profile/{fact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_memory_profile_fact(
    fact_id: int,
    db: DbConn,
) -> None:
    """Delete an L1 user profile fact by ID."""
    deleted = await delete_profile_fact(db, fact_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Profile fact not found")


@router.get("/memory/search", response_model=list[MemorySearchHit])
async def search_memory_endpoint(
    db: DbConn,
    q: Annotated[str, Query(min_length=1)] = "",
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[MemorySearchHit]:
    """Search conversation and diary memory using hybrid FTS5/LIKE + optional vector RRF."""
    return await search_conversation_memory(db, query=q, limit=limit)
