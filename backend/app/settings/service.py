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
from app.llm.factory import build_client_from_params, create_llm_client
from app.settings.providers import resolve_raw_api_key
from app.settings.schemas import (
    AppSettingsResponse,
    AppSettingsUpdate,
    ConnectionTestResponse,
    LLMInlineProbeRequest,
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
    feature_habits_enabled: bool = True
    feature_proactive_enabled: bool = True
    feature_reviews_enabled: bool = True
    feature_diary_enabled: bool = True
    chat_bubble_split_enabled: bool = True


def _parse_bool(raw: str, default: bool = True) -> bool:
    cleaned = raw.strip().lower()
    if cleaned in ("0", "false", "no", "off"):
        return False
    if cleaned in ("1", "true", "yes", "on"):
        return True
    return default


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
        feature_habits_enabled=_parse_bool(_resolve_value("feature_habits_enabled", db_map, "true")),
        feature_proactive_enabled=_parse_bool(_resolve_value("feature_proactive_enabled", db_map, "true")),
        feature_reviews_enabled=_parse_bool(_resolve_value("feature_reviews_enabled", db_map, "true")),
        feature_diary_enabled=_parse_bool(_resolve_value("feature_diary_enabled", db_map, "true")),
        chat_bubble_split_enabled=_parse_bool(_resolve_value("chat_bubble_split_enabled", db_map, "true")),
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
        feature_habits_enabled=rt.feature_habits_enabled,
        feature_proactive_enabled=rt.feature_proactive_enabled,
        feature_reviews_enabled=rt.feature_reviews_enabled,
        feature_diary_enabled=rt.feature_diary_enabled,
        chat_bubble_split_enabled=rt.chat_bubble_split_enabled,
    )


async def update_settings(
    db: aiosqlite.Connection,
    payload: AppSettingsUpdate,
) -> AppSettingsResponse:
    """Persist updated settings into SQLite, encrypting secrets and ignoring masked values."""
    updates = payload.model_dump(exclude_none=True)
    for key, val in updates.items():
        if isinstance(val, bool):
            str_val = "true" if val else "false"
        else:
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
        # Keep proactive_enabled in sync when feature_proactive_enabled changes
        if key == "feature_proactive_enabled":
            await db.execute(
                """
                INSERT INTO app_settings (key, value, is_secret, updated_at)
                VALUES ('proactive_enabled', ?, 0, datetime('now'))
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
                """,
                (str_val,),
            )
    await db.commit()
    return await get_masked_settings(db)


async def test_firefly_connection(db: aiosqlite.Connection) -> ConnectionTestResponse:
    """Test connectivity to Firefly III via GET /api/v1/about."""
    rt = await get_runtime_settings(db)
    base_url = rt.firefly_base_url.rstrip("/")
    pat_val = rt.firefly_api_token.strip()
    if not pat_val:
        return ConnectionTestResponse(
            ok=False,
            provider="firefly_iii",
            message="Firefly III API token is not configured.",
        )

    headers = {
        "Authorization": f"Bearer {pat_val}",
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


async def test_llm_connection(
    db: aiosqlite.Connection,
    probe: LLMInlineProbeRequest | None = None,
) -> ConnectionTestResponse:
    """Perform connectivity validation using inline form parameters or saved settings."""
    rt = await get_runtime_settings(db)
    if probe and any(
        v is not None
        for v in (probe.provider_mode, probe.base_url, probe.api_key, probe.model, probe.provider_id)
    ):
        mode = probe.provider_mode or rt.llm_provider_mode
        base_url = probe.base_url if probe.base_url is not None else rt.llm_base_url
        model = probe.model if probe.model is not None else rt.llm_model
        raw_key = await resolve_raw_api_key(db, probe.api_key, probe.provider_id)
        client = build_client_from_params(mode, base_url, raw_key, model)
        ok, msg = await client.test_connection()
        return ConnectionTestResponse(ok=ok, provider=mode, message=msg)

    client = await create_llm_client(db)
    ok, msg = await client.test_connection()
    return ConnectionTestResponse(
        ok=ok,
        provider=rt.llm_provider_mode,
        message=msg,
    )
