"""FastAPI router for /api/v1/settings and /api/v1/settings/providers endpoints."""

from typing import Annotated

import aiosqlite
from fastapi import APIRouter, Body, Depends, HTTPException, status

from app.core.database import get_db
from app.settings.providers import (
    activate_llm_provider,
    create_llm_provider,
    delete_llm_provider,
    discover_provider_models,
    import_litellm_yaml_profile,
    list_llm_providers,
    update_llm_provider,
)
from app.settings.schemas import (
    AppSettingsResponse,
    AppSettingsUpdate,
    ConnectionTestResponse,
    FetchModelsRequest,
    FetchModelsResponse,
    ImportLiteLLMYamlRequest,
    LLMInlineProbeRequest,
    LLMProviderCreate,
    LLMProviderResponse,
    LLMProviderUpdate,
)
from app.settings.service import (
    get_masked_settings,
    test_firefly_connection,
    test_llm_connection,
    update_settings,
)

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])
DbConn = Annotated[aiosqlite.Connection, Depends(get_db)]


@router.get("", response_model=AppSettingsResponse)
async def read_settings(db: DbConn) -> AppSettingsResponse:
    """Get current application settings with secret keys masked."""
    return await get_masked_settings(db)


@router.put("", response_model=AppSettingsResponse)
async def save_settings(payload: AppSettingsUpdate, db: DbConn) -> AppSettingsResponse:
    """Update application settings, encrypting secret keys in SQLite."""
    return await update_settings(db, payload)


@router.post("/test-firefly", response_model=ConnectionTestResponse)
async def check_firefly(db: DbConn) -> ConnectionTestResponse:
    """Test connectivity to the configured Firefly III instance."""
    return await test_firefly_connection(db)


@router.post("/test-llm", response_model=ConnectionTestResponse)
async def check_llm(
    db: DbConn,
    probe: Annotated[LLMInlineProbeRequest | None, Body()] = None,
) -> ConnectionTestResponse:
    """Test connectivity to the LLM provider (accepts optional unsaved inline form values)."""
    return await test_llm_connection(db, probe=probe)


# --- Named LLM Providers & Model Discovery (/api/v1/settings/providers*) ---


@router.get("/providers", response_model=list[LLMProviderResponse])
async def get_providers(db: DbConn) -> list[LLMProviderResponse]:
    """List all named LLM provider profiles."""
    return await list_llm_providers(db)


@router.post(
    "/providers",
    response_model=LLMProviderResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_provider(payload: LLMProviderCreate, db: DbConn) -> LLMProviderResponse:
    """Create a new named LLM provider profile."""
    try:
        return await create_llm_provider(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/providers/{provider_id}", response_model=LLMProviderResponse)
async def edit_provider(
    provider_id: int,
    payload: LLMProviderUpdate,
    db: DbConn,
) -> LLMProviderResponse:
    """Update a named LLM provider profile."""
    updated = await update_llm_provider(db, provider_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="LLM provider not found")
    return updated


@router.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_provider(provider_id: int, db: DbConn) -> None:
    """Delete a named LLM provider profile."""
    deleted = await delete_llm_provider(db, provider_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="LLM provider not found")


@router.post("/providers/{provider_id}/activate", response_model=LLMProviderResponse)
async def activate_provider(provider_id: int, db: DbConn) -> LLMProviderResponse:
    """Activate a named LLM provider profile and sync active settings."""
    activated = await activate_llm_provider(db, provider_id)
    if not activated:
        raise HTTPException(status_code=404, detail="LLM provider not found")
    return activated


@router.post("/providers/fetch-models", response_model=FetchModelsResponse)
async def fetch_models_endpoint(
    payload: FetchModelsRequest,
    db: DbConn,
) -> FetchModelsResponse:
    """Fetch available models from GET {base_url}/models (supports unsaved form values)."""
    return await discover_provider_models(db, payload)


@router.post("/providers/import-litellm-yaml", response_model=LLMProviderResponse)
async def import_litellm_yaml_endpoint(
    payload: ImportLiteLLMYamlRequest,
    db: DbConn,
) -> LLMProviderResponse:
    """Parse LiteLLM config.yaml and create/update a named provider with discovered models."""
    try:
        return await import_litellm_yaml_profile(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
