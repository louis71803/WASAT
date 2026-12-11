"""Factory for instantiating the configured LLMClient (OpenAI SDK or LiteLLM)."""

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


async def create_llm_client(db: aiosqlite.Connection) -> LLMClient:
    """Build an LLMClient instance from SQLite app_settings or .env fallback."""
    if _llm_client_override is not None:
        return _llm_client_override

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

    mode = cfg.get("llm_provider_mode", env.llm_provider_mode)
    base_url = cfg.get("llm_base_url", env.llm_base_url)
    api_key = cfg.get("llm_api_key", env.llm_api_key)
    model = cfg.get("llm_model", env.llm_model)

    if mode == "litellm":
        return LiteLLMClient(model=model, api_key=api_key, base_url=base_url)
    return OpenAICompatibleClient(base_url=base_url, api_key=api_key, model=model)
