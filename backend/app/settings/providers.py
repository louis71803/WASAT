"""Named LLM provider CRUD, activation sync, model discovery, and LiteLLM YAML import."""

import json
import sqlite3

import aiosqlite

from app.core.config import get_settings
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    is_masked_secret,
    mask_secret,
)
from app.llm.base import LLMConfigurationError
from app.llm.discovery import fetch_openai_models, parse_litellm_yaml
from app.settings.schemas import (
    FetchModelsRequest,
    FetchModelsResponse,
    ImportLiteLLMYamlRequest,
    LLMProviderCreate,
    LLMProviderResponse,
    LLMProviderUpdate,
)


def _row_to_provider(row: aiosqlite.Row) -> LLMProviderResponse:
    raw_enc = str(row["api_key_encrypted"] or "")
    dec_key = decrypt_secret(raw_enc) if raw_enc else ""
    try:
        models = json.loads(row["cached_models_json"] or "[]")
        if not isinstance(models, list):
            models = []
    except json.JSONDecodeError:
        models = []

    mode = "litellm" if row["provider_mode"] == "litellm" else "openai_compatible"
    return LLMProviderResponse(
        id=int(row["id"]),
        name=str(row["name"]),
        provider_mode=mode,
        base_url=str(row["base_url"]),
        api_key_masked=mask_secret(dec_key),
        default_model=str(row["default_model"]),
        cached_models=[str(m) for m in models],
        is_active=bool(row["is_active"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


async def _sync_active_to_app_settings(
    db: aiosqlite.Connection,
    provider_mode: str,
    base_url: str,
    api_key_encrypted: str,
    default_model: str,
) -> None:
    """Keep app_settings LLM keys synchronized with the activated named provider."""
    for key, val, is_sec in (
        ("llm_provider_mode", provider_mode, 0),
        ("llm_base_url", base_url, 0),
        ("llm_api_key", api_key_encrypted, 1),
        ("llm_model", default_model, 0),
    ):
        await db.execute(
            """
            INSERT INTO app_settings (key, value, is_secret, updated_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value, is_secret = excluded.is_secret, updated_at = datetime('now')
            """,
            (key, val, is_sec),
        )


async def ensure_default_provider(db: aiosqlite.Connection) -> None:
    """Seed a default named provider from app_settings or .env if llm_providers is empty."""
    row = await (await db.execute("SELECT COUNT(*) AS cnt FROM llm_providers")).fetchone()
    if row and int(row["cnt"]) > 0:
        return
    env = get_settings()
    s_cur = await db.execute(
        "SELECT key, value FROM app_settings WHERE key IN ('llm_provider_mode', 'llm_base_url', 'llm_api_key', 'llm_model')"
    )
    s_map = {r["key"]: str(r["value"]) for r in await s_cur.fetchall()}
    mode, base_url = s_map.get("llm_provider_mode", env.llm_provider_mode), s_map.get("llm_base_url", env.llm_base_url)
    enc_key = s_map.get("llm_api_key") or (encrypt_secret(env.llm_api_key) if env.llm_api_key.strip() else "")
    model = s_map.get("llm_model", env.llm_model)
    await db.execute(
        "INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, cached_models_json, is_active) VALUES (?, ?, ?, ?, ?, ?, 1)",
        ("Default Provider", mode, base_url, enc_key, model, json.dumps([model])),
    )
    await db.commit()


async def list_llm_providers(db: aiosqlite.Connection) -> list[LLMProviderResponse]:
    """List all named LLM providers."""
    await ensure_default_provider(db)
    cursor = await db.execute("SELECT * FROM llm_providers ORDER BY is_active DESC, id ASC")
    return [_row_to_provider(r) for r in await cursor.fetchall()]


async def create_llm_provider(
    db: aiosqlite.Connection,
    payload: LLMProviderCreate,
) -> LLMProviderResponse:
    """Create a new named LLM provider profile."""
    await ensure_default_provider(db)
    enc_key = encrypt_secret(payload.api_key.strip()) if payload.api_key.strip() else ""
    models = list(dict.fromkeys([*payload.cached_models, payload.default_model]))

    if payload.is_active:
        await db.execute("UPDATE llm_providers SET is_active = 0")

    try:
        cursor = await db.execute(
            "INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, cached_models_json, is_active) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (payload.name.strip(), payload.provider_mode, payload.base_url.strip(), enc_key, payload.default_model.strip(), json.dumps(models, ensure_ascii=False), 1 if payload.is_active else 0),
        )
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"Provider name '{payload.name}' already exists.") from exc

    prov_id = cursor.lastrowid or 1
    if payload.is_active:
        await _sync_active_to_app_settings(
            db, payload.provider_mode, payload.base_url.strip(), enc_key, payload.default_model.strip()
        )
    await db.commit()
    cur = await db.execute("SELECT * FROM llm_providers WHERE id = ?", (prov_id,))
    row = await cur.fetchone()
    assert row is not None
    return _row_to_provider(row)


async def update_llm_provider(
    db: aiosqlite.Connection,
    provider_id: int,
    payload: LLMProviderUpdate,
) -> LLMProviderResponse | None:
    """Update a named LLM provider profile, preserving encrypted key if masked."""
    cur = await db.execute("SELECT * FROM llm_providers WHERE id = ?", (provider_id,))
    existing = await cur.fetchone()
    if not existing:
        return None

    name = payload.name.strip() if payload.name is not None else str(existing["name"])
    mode = payload.provider_mode or str(existing["provider_mode"])
    base_url = payload.base_url.strip() if payload.base_url is not None else str(existing["base_url"])
    model = payload.default_model.strip() if payload.default_model is not None else str(existing["default_model"])

    if payload.api_key is None or is_masked_secret(payload.api_key):
        enc_key = str(existing["api_key_encrypted"])
    else:
        enc_key = encrypt_secret(payload.api_key.strip()) if payload.api_key.strip() else ""

    models_json = (
        json.dumps(payload.cached_models, ensure_ascii=False)
        if payload.cached_models is not None
        else str(existing["cached_models_json"])
    )
    is_act = int(payload.is_active) if payload.is_active is not None else int(existing["is_active"])
    if payload.is_active is True:
        await db.execute("UPDATE llm_providers SET is_active = 0")

    await db.execute(
        """
        UPDATE llm_providers
        SET name = ?, provider_mode = ?, base_url = ?, api_key_encrypted = ?,
            default_model = ?, cached_models_json = ?, is_active = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (name, mode, base_url, enc_key, model, models_json, is_act, provider_id),
    )
    if is_act == 1:
        await _sync_active_to_app_settings(db, mode, base_url, enc_key, model)
    await db.commit()

    updated_cur = await db.execute("SELECT * FROM llm_providers WHERE id = ?", (provider_id,))
    updated_row = await updated_cur.fetchone()
    return _row_to_provider(updated_row) if updated_row else None


async def delete_llm_provider(db: aiosqlite.Connection, provider_id: int) -> bool:
    """Delete a named LLM provider; if it was active, promote another or clear cached app_settings."""
    target = await (
        await db.execute("SELECT id, is_active FROM llm_providers WHERE id = ?", (provider_id,))
    ).fetchone()
    if not target:
        return False
    was_active = bool(target["is_active"])
    cur = await db.execute("DELETE FROM llm_providers WHERE id = ?", (provider_id,))
    if was_active:
        nxt = await (
            await db.execute("SELECT * FROM llm_providers ORDER BY updated_at DESC, id DESC LIMIT 1")
        ).fetchone()
        if nxt:
            await db.execute("UPDATE llm_providers SET is_active = 1, updated_at = datetime('now') WHERE id = ?", (nxt["id"],))
            await _sync_active_to_app_settings(
                db, str(nxt["provider_mode"]), str(nxt["base_url"]), str(nxt["api_key_encrypted"] or ""), str(nxt["default_model"])
            )
        else:
            await db.execute(
                "DELETE FROM app_settings WHERE key IN ('llm_provider_mode', 'llm_base_url', 'llm_api_key', 'llm_model')"
            )
    await db.commit()
    return cur.rowcount > 0


async def activate_llm_provider(db: aiosqlite.Connection, provider_id: int) -> LLMProviderResponse | None:
    """Set a named provider as active and synchronize app_settings."""
    return await update_llm_provider(db, provider_id, LLMProviderUpdate(is_active=True))


async def resolve_raw_api_key(
    db: aiosqlite.Connection, candidate_key: str | None, provider_id: int | None = None
) -> str:
    """Resolve plaintext API key from inline form input, provider_id, or app_settings."""
    if candidate_key is not None and not is_masked_secret(candidate_key):
        return candidate_key.strip()
    if provider_id is not None:
        row = await (
            await db.execute("SELECT api_key_encrypted FROM llm_providers WHERE id = ?", (provider_id,))
        ).fetchone()
        if row and row["api_key_encrypted"]:
            return decrypt_secret(str(row["api_key_encrypted"]))
    s_row = await (
        await db.execute("SELECT value, is_secret FROM app_settings WHERE key = 'llm_api_key'")
    ).fetchone()
    if s_row and s_row["value"]:
        return decrypt_secret(str(s_row["value"])) if s_row["is_secret"] else str(s_row["value"])
    return get_settings().llm_api_key


async def discover_provider_models(
    db: aiosqlite.Connection, req: FetchModelsRequest
) -> FetchModelsResponse:
    """Probe GET {base_url}/models using inline form values and cache models if provider_id given."""
    raw_key = await resolve_raw_api_key(db, req.api_key, req.provider_id)
    try:
        models = await fetch_openai_models(base_url=req.base_url, raw_secret=raw_key)
    except LLMConfigurationError as exc:
        return FetchModelsResponse(ok=False, models=[], message=exc.message)

    if req.provider_id is not None and models:
        await db.execute(
            "UPDATE llm_providers SET cached_models_json = ?, updated_at = datetime('now') WHERE id = ?",
            (json.dumps(models, ensure_ascii=False), req.provider_id),
        )
        await db.commit()

    return FetchModelsResponse(
        ok=True,
        models=models,
        message=f"成功探測到 {len(models)} 個模型。" if models else "端點連線成功，但未回傳模型清單。",
    )


async def import_litellm_yaml_profile(
    db: aiosqlite.Connection,
    req: ImportLiteLLMYamlRequest,
) -> LLMProviderResponse:
    """Parse LiteLLM config.yaml and upsert a named provider profile with its model_list."""
    await ensure_default_provider(db)
    models, yaml_master_key = parse_litellm_yaml(req.yaml_content)
    effective_key = req.api_key.strip() or (yaml_master_key or "")
    default_model = models[0]

    cur = await db.execute("SELECT id FROM llm_providers WHERE name = ?", (req.name.strip(),))
    existing = await cur.fetchone()
    if existing:
        updated = await update_llm_provider(
            db, int(existing["id"]),
            LLMProviderUpdate(
                provider_mode="openai_compatible", base_url=req.base_url.strip(),
                api_key=effective_key if effective_key else None, default_model=default_model,
                cached_models=models, is_active=req.activate,
            ),
        )
        assert updated is not None
        return updated

    return await create_llm_provider(
        db,
        LLMProviderCreate(
            name=req.name.strip(), provider_mode="openai_compatible", base_url=req.base_url.strip(),
            api_key=effective_key, default_model=default_model, cached_models=models, is_active=req.activate,
        ),
    )
