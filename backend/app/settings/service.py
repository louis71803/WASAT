"""Business logic for reading, encrypting, masking, and testing system settings."""

from dataclasses import dataclass

import aiosqlite
import httpx

from app.core.config import get_settings
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    is_masked_secret,
    mask_secret,
)
from app.settings.schemas import (
    AppSettingsResponse,
    AppSettingsUpdate,
    ConnectionTestResponse,
)

SECRET_KEYS = {"llm_api_key", "firefly_api_token"}


@dataclass(frozen=True, slots=True)
class RuntimeSettings:
    """Decrypted runtime configuration for internal backend services."""

    user_name: str
    bot_name: str
    timezone: str
    currency: str
    llm_provider_mode: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    firefly_base_url: str
    firefly_api_token: str


async def _load_db_map(db: aiosqlite.Connection) -> dict[str, tuple[str, bool]]:
    """Fetch all rows from app_settings as {key: (raw_value, is_secret)}."""
    cursor = await db.execute("SELECT key, value, is_secret FROM app_settings")
    rows = await cursor.fetchall()
    return {row["key"]: (row["value"], bool(row["is_secret"])) for row in rows}


def _resolve_value(
    key: str,
    db_map: dict[str, tuple[str, bool]],
    fallback: str,
) -> str:
    """Resolve a setting value from DB (decrypting if secret) or fallback to .env config."""
    if key in db_map:
        raw_val, is_sec = db_map[key]
        return decrypt_secret(raw_val) if is_sec else raw_val
    return fallback


async def get_runtime_settings(db: aiosqlite.Connection) -> RuntimeSettings:
    """Return full decrypted settings merging SQLite overrides with .env defaults."""
    env = get_settings()
    db_map = await _load_db_map(db)
    return RuntimeSettings(
        user_name=_resolve_value("user_name", db_map, "Master"),
        bot_name=_resolve_value("bot_name", db_map, "W.A.S.A.T."),
        timezone=_resolve_value("timezone", db_map, env.wasat_timezone),
        currency=_resolve_value("currency", db_map, "TWD"),
        llm_provider_mode=_resolve_value("llm_provider_mode", db_map, env.llm_provider_mode),
        llm_base_url=_resolve_value("llm_base_url", db_map, env.llm_base_url),
        llm_api_key=_resolve_value("llm_api_key", db_map, env.llm_api_key),
        llm_model=_resolve_value("llm_model", db_map, env.llm_model),
        firefly_base_url=_resolve_value("firefly_base_url", db_map, env.firefly_base_url),
        firefly_api_token=_resolve_value("firefly_api_token", db_map, env.firefly_api_token),
    )


async def get_masked_settings(db: aiosqlite.Connection) -> AppSettingsResponse:
    """Return settings with sensitive tokens masked as sk-****1234."""
    rt = await get_runtime_settings(db)
    mode = "litellm" if rt.llm_provider_mode == "litellm" else "openai_compatible"
    return AppSettingsResponse(
        user_name=rt.user_name,
        bot_name=rt.bot_name,
        timezone=rt.timezone,
        currency=rt.currency,
        llm_provider_mode=mode,
        llm_base_url=rt.llm_base_url,
        llm_api_key=mask_secret(rt.llm_api_key),
        llm_model=rt.llm_model,
        firefly_base_url=rt.firefly_base_url,
        firefly_api_token=mask_secret(rt.firefly_api_token),
    )


async def update_settings(
    db: aiosqlite.Connection,
    payload: AppSettingsUpdate,
) -> AppSettingsResponse:
    """Persist updated settings into SQLite, encrypting secrets and ignoring masked values."""
    updates = payload.model_dump(exclude_none=True)
    for key, val in updates.items():
        str_val = str(val).strip()
        is_sec = key in SECRET_KEYS
        if is_sec and is_masked_secret(str_val):
            continue
        stored_val = encrypt_secret(str_val) if is_sec else str_val
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret, updated_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                is_secret = excluded.is_secret,
                updated_at = datetime('now')
            """,
            (key, stored_val, 1 if is_sec else 0),
        )
    await db.commit()
    return await get_masked_settings(db)


async def test_firefly_connection(db: aiosqlite.Connection) -> ConnectionTestResponse:
    """Test connectivity to Firefly III via GET /api/v1/about."""
    rt = await get_runtime_settings(db)
    base_url = rt.firefly_base_url.rstrip("/")
    token = rt.firefly_api_token.strip()
    if not token:
        return ConnectionTestResponse(
            ok=False,
            provider="firefly_iii",
            message="Firefly III API token is not configured.",
        )

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(f"{base_url}/api/v1/about", headers=headers)
        if resp.status_code == 200:
            data = resp.json().get("data", {})
            version = data.get("version", "unknown")
            return ConnectionTestResponse(
                ok=True,
                provider="firefly_iii",
                message=f"Connected to Firefly III v{version}",
            )
        return ConnectionTestResponse(
            ok=False,
            provider="firefly_iii",
            message=f"Firefly III returned HTTP {resp.status_code}",
        )
    except httpx.HTTPError as exc:
        return ConnectionTestResponse(
            ok=False,
            provider="firefly_iii",
            message=f"Firefly III connection failed: {exc}",
        )


async def test_llm_connection(db: aiosqlite.Connection) -> ConnectionTestResponse:
    """Perform baseline connectivity/configuration validation for the active LLM track."""
    rt = await get_runtime_settings(db)
    provider = rt.llm_provider_mode
    if not rt.llm_api_key.strip():
        return ConnectionTestResponse(
            ok=False,
            provider=provider,
            message="LLM API key is not configured.",
        )

    base_url = rt.llm_base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {rt.llm_api_key.strip()}"}
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(f"{base_url}/models", headers=headers)
        if resp.status_code == 200:
            return ConnectionTestResponse(
                ok=True,
                provider=provider,
                message=f"LLM endpoint reachable (model: {rt.llm_model})",
            )
        return ConnectionTestResponse(
            ok=False,
            provider=provider,
            message=f"LLM endpoint returned HTTP {resp.status_code}",
        )
    except httpx.HTTPError as exc:
        return ConnectionTestResponse(
            ok=False,
            provider=provider,
            message=f"LLM endpoint unreachable: {exc}",
        )
