"""Factory for instantiating configured LLMClients by role, provider ID, or fallback settings."""

import aiosqlite

from app.core.security import decrypt_secret
from app.llm.base import LLMClient, LLMConfigurationError
from app.llm.litellm_client import LiteLLMClient
from app.llm.openai_client import OpenAICompatibleClient
from app.llm.roles import resolve_role_endpoint

_llm_client_override: LLMClient | None = None
_role_llm_client_overrides: dict[str, LLMClient] = {}


def set_llm_client_override(client: LLMClient | None) -> None:
    """Override the active LLMClient (used by tests to inject deterministic mock LLMs)."""
    global _llm_client_override
    _llm_client_override = client
    if client is None:
        _role_llm_client_overrides.clear()


def set_role_llm_client_override(role: str, client: LLMClient | None) -> None:
    """Override the LLMClient for a specific role (e.g. 'vision' vs 'chat' in tests)."""
    if client is None:
        _role_llm_client_overrides.pop(role, None)
    else:
        _role_llm_client_overrides[role] = client


def has_role_client_override(role: str) -> bool:
    """Return True when a test explicitly registered a per-role mock LLM client."""
    return role in _role_llm_client_overrides


def build_client_from_params(
    provider_mode: str,
    base_url: str,
    raw_secret: str,
    model: str,
    *,
    timeout: float = 30.0,
) -> LLMClient:
    """Instantiate an LLMClient directly from explicit parameters."""
    if provider_mode == "litellm":
        return LiteLLMClient(model=model, raw_secret=raw_secret, base_url=base_url, timeout=timeout)
    return OpenAICompatibleClient(base_url=base_url, raw_secret=raw_secret, model=model, timeout=timeout)


async def is_role_configured(
    db: aiosqlite.Connection,
    role: str,
) -> bool:
    """Return True only when an explicit role override or DB role endpoint is configured."""
    if role in _role_llm_client_overrides:
        return True
    ep = await resolve_role_endpoint(db, role)
    return ep.configured


async def get_llm_client_for_role(
    db: aiosqlite.Connection,
    role: str = "chat",
) -> LLMClient:
    """Resolve and build an LLMClient for a named model role (chat/worker/vision/decision)."""
    if role in _role_llm_client_overrides:
        return _role_llm_client_overrides[role]
    if role != "decision" and _llm_client_override is not None:
        return _llm_client_override

    ep = await resolve_role_endpoint(db, role)
    if not ep.configured and role == "decision":
        raise LLMConfigurationError("Decision model role is not configured.")
    if role == "decision" and _llm_client_override is not None:
        return _llm_client_override
    role_timeout = 4.0 if role == "decision" else (60.0 if role in ("worker", "vision") else 30.0)
    return build_client_from_params(
        provider_mode=ep.provider_mode,
        base_url=ep.base_url,
        raw_secret=ep.api_key,
        model=ep.model,
        timeout=role_timeout,
    )


async def create_llm_client(db: aiosqlite.Connection) -> LLMClient:
    """Build the primary chat LLMClient from active provider, app_settings, or .env fallback."""
    return await get_llm_client_for_role(db, "chat")


async def get_llm_client_for_provider(
    db: aiosqlite.Connection,
    provider_id: int | None = None,
) -> LLMClient:
    """Resolve LLMClient for an explicit provider_id (backward-compatible) or worker role."""
    if _llm_client_override is not None:
        return _llm_client_override

    if provider_id is None:
        return await get_llm_client_for_role(db, "worker")

    cursor = await db.execute(
        """
        SELECT provider_mode, base_url, api_key_encrypted, default_model
        FROM llm_providers
        WHERE id = ?
        """,
        (provider_id,),
    )
    row = await cursor.fetchone()
    if row:
        return build_client_from_params(
            provider_mode=str(row["provider_mode"]),
            base_url=str(row["base_url"]),
            raw_secret=decrypt_secret(str(row["api_key_encrypted"])),
            model=str(row["default_model"]),
        )

    return await create_llm_client(db)
