"""Factory for instantiating the configured LLMClient (active provider, settings, or .env)."""

import aiosqlite

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.llm.base import LLMClient
from app.llm.litellm_client import LiteLLMClient
from app.llm.openai_client import OpenAICompatibleClient

_llm_client_override: LLMClient | None = None


def set_llm_client_override(client: LLMClient | None) -> None:
    """Override the active LLMClient (used by tests to inject deterministic mock LLMs)."""
    global _llm_client_override
    _llm_client_override = client


def build_client_from_params(
    provider_mode: str,
    base_url: str,
    raw_secret: str,
    model: str,
) -> LLMClient:
    """Instantiate an LLMClient directly from explicit parameters."""
    if provider_mode == "litellm":
        return LiteLLMClient(model=model, raw_secret=raw_secret, base_url=base_url)
    return OpenAICompatibleClient(base_url=base_url, raw_secret=raw_secret, model=model)


async def create_llm_client(db: aiosqlite.Connection) -> LLMClient:
    """Build an LLMClient from active llm_providers row, app_settings, or .env fallback."""
    if _llm_client_override is not None:
        return _llm_client_override

    # 1. Check if there is an active named provider in llm_providers
    prov_cursor = await db.execute(
        """
        SELECT provider_mode, base_url, api_key_encrypted, default_model
        FROM llm_providers
        WHERE is_active = 1
        ORDER BY id DESC
        LIMIT 1
        """
    )
    active_prov = await prov_cursor.fetchone()

    # 2. Load app_settings overrides
    env = get_settings()
    cursor = await db.execute(
        """
        SELECT key, value, is_secret FROM app_settings
        WHERE key IN ('llm_provider_mode', 'llm_base_url', 'llm_api_key', 'llm_model')
        """
    )
    rows = await cursor.fetchall()
    cfg: dict[str, str] = {}
    for row in rows:
        cfg[row["key"]] = decrypt_secret(row["value"]) if row["is_secret"] else row["value"]

    if cfg:
        mode = cfg.get("llm_provider_mode", env.llm_provider_mode)
        base_url = cfg.get("llm_base_url", env.llm_base_url)
        raw_secret = cfg.get("llm_api_key", env.llm_api_key)
        model = cfg.get("llm_model", env.llm_model)
        return build_client_from_params(mode, base_url, raw_secret, model)

    if active_prov:
        return build_client_from_params(
            provider_mode=str(active_prov["provider_mode"]),
            base_url=str(active_prov["base_url"]),
            raw_secret=decrypt_secret(str(active_prov["api_key_encrypted"])),
            model=str(active_prov["default_model"]),
        )

    return build_client_from_params(
        env.llm_provider_mode,
        env.llm_base_url,
        env.llm_api_key,
        env.llm_model,
    )


async def get_llm_client_for_provider(
    db: aiosqlite.Connection,
    provider_id: int | None = None,
) -> LLMClient:
    """Resolve LLMClient for a specific worker provider_id, falling back to primary client."""
    if _llm_client_override is not None:
        return _llm_client_override

    if provider_id is not None:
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
