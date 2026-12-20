"""FastAPI router for /api/v1/settings/model-roles unified five-role model routing."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel

from app.core.database import get_db
from app.llm.roles import (
    ModelRole,
    get_model_roles_config,
    test_role_connection,
    update_model_roles_config,
)

router = APIRouter(prefix="/api/v1/settings/model-roles", tags=["model-roles"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


class RoleAssignmentResponse(BaseModel):
    """Assigned and resolved effective state of a single model role."""

    role: ModelRole
    provider_id: int | None = None
    model: str = ""
    effective_provider_id: int | None = None
    effective_provider_name: str = ""
    effective_model: str = ""
    inherits_chat: bool = False
    configured: bool = False


class ModelRolesResponse(BaseModel):
    """Response model for GET and PUT /api/v1/settings/model-roles."""

    chat: RoleAssignmentResponse
    worker: RoleAssignmentResponse
    embedding: RoleAssignmentResponse
    vision: RoleAssignmentResponse
    decision: RoleAssignmentResponse


class RoleAssignmentInput(BaseModel):
    """Single role assignment payload."""

    provider_id: int | None = None
    model: str | None = None


class ModelRolesUpdateRequest(BaseModel):
    """Batch update payload for PUT /api/v1/settings/model-roles."""

    chat: RoleAssignmentInput | None = None
    worker: RoleAssignmentInput | None = None
    embedding: RoleAssignmentInput | None = None
    vision: RoleAssignmentInput | None = None
    decision: RoleAssignmentInput | None = None


class RoleTestRequest(BaseModel):
    """Optional unsaved form override for POST /api/v1/settings/model-roles/{role}/test."""

    provider_id: int | None = None
    model: str | None = None


class RoleConnectionTestResponse(BaseModel):
    """Connectivity probe result for a single role."""

    ok: bool
    role: ModelRole
    provider_name: str = ""
    model: str = ""
    latency_ms: int = 0
    dimensions: int | None = None
    message: str = ""


@router.get("", response_model=ModelRolesResponse)
async def read_model_roles(db: DbConn) -> ModelRolesResponse:
    """Return configured and effective model assignments across all five roles."""
    data = await get_model_roles_config(db)
    return ModelRolesResponse(**data)


@router.put("", response_model=ModelRolesResponse)
async def save_model_roles(
    payload: ModelRolesUpdateRequest,
    db: DbConn,
) -> ModelRolesResponse:
    """Update one or more role assignments and synchronize legacy compatibility keys."""
    raw_updates = {
        role: getattr(payload, role).model_dump()
        for role in ("chat", "worker", "embedding", "vision", "decision")
        if getattr(payload, role) is not None
    }
    try:
        data = await update_model_roles_config(db, raw_updates)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ModelRolesResponse(**data)


@router.post("/{role}/test", response_model=RoleConnectionTestResponse)
async def probe_model_role(
    role: ModelRole,
    db: DbConn,
    payload: Annotated[RoleTestRequest | None, Body()] = None,
) -> RoleConnectionTestResponse:
    """Test connectivity for a specific role, optionally using unsaved form overrides."""
    provider_set = payload is not None and "provider_id" in payload.model_fields_set
    model_set = payload is not None and "model" in payload.model_fields_set
    res = await test_role_connection(
        db,
        role,
        override_provider_id=payload.provider_id if payload is not None else None,
        override_model=payload.model if payload is not None else None,
        provider_override_set=provider_set,
        model_override_set=model_set,
    )
    return RoleConnectionTestResponse(**res)
