"""FastAPI router for /api/v1/agent/* (SSE chat, conversations, personas, memory)."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.agent.loop import (
    get_conversation_detail,
    list_conversations,
    run_agent_chat_sync,
    stream_agent_chat,
)
from app.agent.memory import (
    list_profile_facts,
    search_conversation_memory,
    upsert_profile_fact,
)
from app.agent.persona import list_personas, update_persona
from app.agent.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationDetailResponse,
    ConversationSummary,
    MemorySearchHit,
    PersonaResponse,
    PersonaUpdateRequest,
    ProfileFactResponse,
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
    if payload.stream:
        return StreamingResponse(
            stream_agent_chat(
                db,
                user_message=payload.message,
                conversation_id=payload.conversation_id,
                channel=payload.channel,
            ),
            media_type="text/event-stream",
        )
    return await run_agent_chat_sync(
        db,
        user_message=payload.message,
        conversation_id=payload.conversation_id,
        channel=payload.channel,
    )


@router.get("/conversations", response_model=list[ConversationSummary])
async def read_conversations(db: DbConn) -> list[ConversationSummary]:
    """List all conversation threads."""
    return await list_conversations(db)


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


@router.get("/personas", response_model=list[PersonaResponse])
async def read_personas(db: DbConn) -> list[PersonaResponse]:
    """List all Agent persona presets."""
    return await list_personas(db)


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


@router.get("/memory/search", response_model=list[MemorySearchHit])
async def search_memory_endpoint(
    db: DbConn,
    q: Annotated[str, Query(min_length=1)] = "",
) -> list[MemorySearchHit]:
    """Search conversation history using FTS5 trigram or short-CJK LIKE fallback."""
    return await search_conversation_memory(db, query=q)
