"""Unified five-role model routing, legacy key migration, and per-role connectivity probes."""

import time
from dataclasses import dataclass
from typing import Any, Literal

import aiosqlite

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.llm.decision_client import probe_decision_role_endpoint
from app.llm.discovery import resolve_effective_api_key
from app.llm.embedding_client import EmbeddingClientError, embed_texts
from app.llm.litellm_client import LiteLLMClient
from app.llm.openai_client import OpenAICompatibleClient

ModelRole = Literal["chat", "worker", "embedding", "vision", "decision"]
MODEL_ROLES: tuple[ModelRole, ...] = ("chat", "worker", "embedding", "vision", "decision")

_SETTINGS_KEYS = (
    "llm_provider_mode", "llm_base_url", "llm_api_key", "llm_model",
    "role_worker_provider_id", "role_worker_model", "worker_provider_id",
    "role_embedding_provider_id", "role_embedding_model",
    "embedding_source_mode", "embedding_provider_id", "embedding_model",
    "embedding_custom_base_url", "embedding_custom_api_key",
    "role_vision_provider_id", "role_vision_model",
    "role_decision_provider_id", "role_decision_model",
)


@dataclass(frozen=True, slots=True)
class _ProviderRec:
    id: int
    name: str
    provider_mode: str
    base_url: str
    raw_key: str
    api_key_encrypted: str
    default_model: str
    is_active: bool


@dataclass(frozen=True, slots=True)
class ResolvedRoleEndpoint:
    """Resolved connection parameters for a specific W.A.S.A.T. model role."""

    role: ModelRole
    provider_mode: str
    base_url: str
    api_key: str
    model: str
    provider_id: int | None
    provider_name: str
    configured: bool
    inherits_chat: bool


def _parse_int_id(raw: str | None) -> int | None:
    cleaned = (raw or "").strip()
    return int(cleaned) if cleaned.isdigit() else None


def _ep_from_provider(
    role: ModelRole, p: _ProviderRec, model: str, *, inherits_chat: bool = False
) -> ResolvedRoleEndpoint:
    return ResolvedRoleEndpoint(
        role=role, provider_mode=p.provider_mode, base_url=p.base_url,
        api_key=resolve_effective_api_key(p.base_url, p.raw_key), model=model,
        provider_id=p.id, provider_name=p.name, configured=bool(p.base_url and model),
        inherits_chat=inherits_chat,
    )


async def _upsert_setting(
    db: aiosqlite.Connection, key: str, value: str, *, is_secret: int = 0
) -> None:
    await db.execute(
        "INSERT INTO app_settings (key, value, is_secret, updated_at) VALUES (?, ?, ?, datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, is_secret = excluded.is_secret, updated_at = datetime('now')",
        (key, value, is_secret),
    )


async def _load_state(
    db: aiosqlite.Connection,
) -> tuple[dict[int, _ProviderRec], _ProviderRec | None, dict[str, str]]:
    p_rows = await (await db.execute("SELECT * FROM llm_providers ORDER BY is_active DESC, id ASC")).fetchall()
    providers: dict[int, _ProviderRec] = {}
    active_prov: _ProviderRec | None = None
    for r in p_rows:
        enc = str(r["api_key_encrypted"] or "")
        rec = _ProviderRec(
            id=int(r["id"]), name=str(r["name"]),
            provider_mode=str(r["provider_mode"] or "openai_compatible"),
            base_url=str(r["base_url"] or "").strip(),
            raw_key=decrypt_secret(enc) if enc else "", api_key_encrypted=enc,
            default_model=str(r["default_model"] or "").strip(), is_active=bool(r["is_active"]),
        )
        providers[rec.id] = rec
        if rec.is_active and (active_prov is None or rec.id > active_prov.id):
            active_prov = rec

    ph = ", ".join("?" for _ in _SETTINGS_KEYS)
    s_rows = await (await db.execute(f"SELECT key, value, is_secret FROM app_settings WHERE key IN ({ph})", _SETTINGS_KEYS)).fetchall()
    s_map = {
        str(r["key"]): (decrypt_secret(str(r["value"] or "")) if r["is_secret"] else str(r["value"] or ""))
        for r in s_rows
    }
    return providers, active_prov, s_map


def _stored_role_values(role: ModelRole, s_map: dict[str, str]) -> tuple[int | None, str]:
    if role == "worker":
        pid = _parse_int_id(s_map["role_worker_provider_id"] if "role_worker_provider_id" in s_map else s_map.get("worker_provider_id"))
        return pid, s_map.get("role_worker_model", "").strip()
    if role == "embedding":
        pid = _parse_int_id(s_map["role_embedding_provider_id"] if "role_embedding_provider_id" in s_map else s_map.get("embedding_provider_id"))
        model = (s_map["role_embedding_model"] if "role_embedding_model" in s_map else s_map.get("embedding_model", "")).strip()
        return pid, model
    return _parse_int_id(s_map.get(f"role_{role}_provider_id")), s_map.get(f"role_{role}_model", "").strip()


def _resolve_chat(
    providers: dict[int, _ProviderRec], active_prov: _ProviderRec | None, s_map: dict[str, str],
    override_pid: int | None, override_model: str | None, pid_set: bool, model_set: bool,
) -> ResolvedRoleEndpoint:
    env = get_settings()
    if pid_set and override_pid is not None and override_pid in providers:
        p = providers[override_pid]
        m = (override_model or "").strip() if model_set and (override_model or "").strip() else p.default_model
        return _ep_from_provider("chat", p, m)

    if any(k in s_map for k in ("llm_provider_mode", "llm_base_url", "llm_api_key", "llm_model")):
        mode = s_map.get("llm_provider_mode") or (active_prov.provider_mode if active_prov else env.llm_provider_mode)
        url = (s_map.get("llm_base_url") or (active_prov.base_url if active_prov else env.llm_base_url)).strip()
        key = s_map.get("llm_api_key") or (active_prov.raw_key if active_prov else "") or env.llm_api_key
        model = (s_map.get("llm_model") or (active_prov.default_model if active_prov else env.llm_model)).strip()
    elif active_prov is not None:
        mode, url, key, model = active_prov.provider_mode, active_prov.base_url, active_prov.raw_key, active_prov.default_model
    else:
        mode, url, key, model = env.llm_provider_mode, env.llm_base_url.strip(), env.llm_api_key, env.llm_model.strip()

    if model_set and (override_model or "").strip():
        model = (override_model or "").strip()
    return ResolvedRoleEndpoint(
        role="chat", provider_mode=mode, base_url=url, api_key=resolve_effective_api_key(url, key), model=model,
        provider_id=active_prov.id if active_prov else None,
        provider_name=active_prov.name if active_prov else "Default LLM",
        configured=bool(url and model), inherits_chat=False,
    )


def _resolve_from_state(
    role: ModelRole, providers: dict[int, _ProviderRec], active_prov: _ProviderRec | None, s_map: dict[str, str],
    override_pid: int | None = None, override_model: str | None = None, pid_set: bool = False, model_set: bool = False,
) -> tuple[int | None, str, ResolvedRoleEndpoint]:
    chat_ep = _resolve_chat(
        providers, active_prov, s_map,
        override_pid if role == "chat" else None, override_model if role == "chat" else None,
        pid_set if role == "chat" else False, model_set if role == "chat" else False,
    )
    if role == "chat":
        return chat_ep.provider_id, chat_ep.model, chat_ep

    stored_pid, stored_model = _stored_role_values(role, s_map)
    pid = override_pid if (pid_set or override_pid is not None) else stored_pid
    model_in = (override_model or "").strip() if (model_set or override_model is not None) else stored_model
    chosen = providers.get(pid) if pid is not None else None

    if role == "embedding":
        if not pid_set and pid is None and s_map.get("embedding_source_mode") == "custom" and s_map.get("embedding_custom_base_url", "").strip():
            c_url = s_map["embedding_custom_base_url"].strip()
            c_key = resolve_effective_api_key(c_url, s_map.get("embedding_custom_api_key", ""))
            return None, model_in, ResolvedRoleEndpoint("embedding", "openai_compatible", c_url, c_key, model_in, None, "Custom Embedding API", bool(c_url and model_in), False)
        if chosen is not None:
            return pid, model_in, _ep_from_provider("embedding", chosen, model_in)
        fb = active_prov or (next(iter(providers.values())) if providers else None)
        if fb is not None:
            return pid, model_in, _ep_from_provider("embedding", fb, model_in)
        return pid, model_in, ResolvedRoleEndpoint("embedding", chat_ep.provider_mode, chat_ep.base_url, chat_ep.api_key, model_in, chat_ep.provider_id, chat_ep.provider_name, bool(chat_ep.base_url and model_in), False)

    if role == "decision" and chosen is None and not model_in:
        return None, "", ResolvedRoleEndpoint("decision", "openai_compatible", "", "", "", None, "", False, False)
    if chosen is not None:
        return pid, model_in, _ep_from_provider(role, chosen, model_in or chosen.default_model)
    eff_model = model_in or chat_ep.model
    return pid, model_in, ResolvedRoleEndpoint(
        role, chat_ep.provider_mode, chat_ep.base_url, chat_ep.api_key, eff_model,
        chat_ep.provider_id, chat_ep.provider_name, bool(chat_ep.base_url and eff_model),
        role != "decision" and not model_in,
    )


async def resolve_role_endpoint(
    db: aiosqlite.Connection, role: str, override_provider_id: int | None = None, override_model: str | None = None,
    *, provider_override_set: bool = False, model_override_set: bool = False,
) -> ResolvedRoleEndpoint:
    """Resolve effective connection parameters for a role (with optional unsaved form overrides)."""
    if role not in MODEL_ROLES:
        raise ValueError(f"Unsupported model role: {role}")
    providers, active_prov, s_map = await _load_state(db)
    _, _, ep = _resolve_from_state(role, providers, active_prov, s_map, override_provider_id, override_model, provider_override_set, model_override_set)
    return ep


async def get_model_roles_config(db: aiosqlite.Connection) -> dict[str, dict[str, Any]]:
    """Return assigned and effective routing configuration for all five roles."""
    providers, active_prov, s_map = await _load_state(db)
    out: dict[str, dict[str, Any]] = {}
    for role in MODEL_ROLES:
        raw_pid, raw_model, ep = _resolve_from_state(role, providers, active_prov, s_map)
        out[role] = {
            "role": role, "provider_id": raw_pid, "model": raw_model,
            "effective_provider_id": ep.provider_id, "effective_provider_name": ep.provider_name,
            "effective_model": ep.model, "inherits_chat": ep.inherits_chat, "configured": ep.configured,
        }
    return out


async def update_model_roles_config(
    db: aiosqlite.Connection, updates: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Persist role assignments with bidirectional compatibility sync to legacy settings keys."""
    providers, active_prov, _ = await _load_state(db)
    if "chat" in updates and updates["chat"] is not None:
        chat_u = updates["chat"]
        req_pid = chat_u.get("provider_id")
        target = providers.get(req_pid) if req_pid is not None else active_prov
        if req_pid is not None and target is None:
            raise ValueError(f"LLM provider {req_pid} not found.")
        req_model = str(chat_u.get("model") or "").strip()
        if target is not None:
            final_model = req_model or target.default_model
            await db.execute("UPDATE llm_providers SET is_active = 0")
            await db.execute("UPDATE llm_providers SET is_active = 1, default_model = ?, updated_at = datetime('now') WHERE id = ?", (final_model, target.id))
            for k, v, sec in (("llm_provider_mode", target.provider_mode, 0), ("llm_base_url", target.base_url, 0), ("llm_api_key", target.api_key_encrypted, 1), ("llm_model", final_model, 0)):
                await _upsert_setting(db, k, v, is_secret=sec)
        elif req_model:
            await _upsert_setting(db, "llm_model", req_model)

    for role in ("worker", "embedding", "vision", "decision"):
        item = updates.get(role)
        if item is None:
            continue
        pid = item.get("provider_id")
        if pid is not None and pid not in providers:
            raise ValueError(f"LLM provider {pid} not found for role '{role}'.")
        pid_str, model_str = (str(pid) if pid is not None else ""), str(item.get("model") or "").strip()
        await _upsert_setting(db, f"role_{role}_provider_id", pid_str)
        await _upsert_setting(db, f"role_{role}_model", model_str)
        if role == "worker":
            await _upsert_setting(db, "worker_provider_id", pid_str)
        elif role == "embedding":
            for k, v in (("embedding_source_mode", "provider"), ("embedding_provider_id", pid_str), ("embedding_model", model_str)):
                await _upsert_setting(db, k, v)
    await db.commit()
    return await get_model_roles_config(db)


async def test_role_connection(
    db: aiosqlite.Connection, role: str, override_provider_id: int | None = None, override_model: str | None = None,
    *, provider_override_set: bool = False, model_override_set: bool = False,
) -> dict[str, Any]:
    """Probe connectivity for a single role (embedding hits /embeddings; others test LLMClient)."""
    ep = await resolve_role_endpoint(db, role, override_provider_id, override_model, provider_override_set=provider_override_set, model_override_set=model_override_set)
    if not ep.configured:
        msg = "決策閘門尚未指派模型。" if role == "decision" else f"{role} 角色尚未設定可用連線或模型。"
        return {"ok": False, "role": role, "provider_name": ep.provider_name, "model": ep.model, "latency_ms": 0, "dimensions": None, "message": msg}
    started = time.perf_counter()
    if role == "embedding":
        try:
            vecs = await embed_texts(ep.base_url, ep.api_key, ep.model, ["WASAT embedding probe"], timeout=10.0)
            ms, dims = int((time.perf_counter() - started) * 1000), (len(vecs[0]) if vecs else 0)
            return {"ok": True, "role": role, "provider_name": ep.provider_name, "model": ep.model, "latency_ms": ms, "dimensions": dims, "message": f"維度 {dims} · {ms}ms"}
        except EmbeddingClientError as exc:
            ms = int((time.perf_counter() - started) * 1000)
            return {"ok": False, "role": role, "provider_name": ep.provider_name, "model": ep.model, "latency_ms": ms, "dimensions": None, "message": exc.message}
    if role == "decision":
        return await probe_decision_role_endpoint(db, ep)
    client = LiteLLMClient(model=ep.model, raw_secret=ep.api_key, base_url=ep.base_url, timeout=15.0) if ep.provider_mode == "litellm" else OpenAICompatibleClient(base_url=ep.base_url, raw_secret=ep.api_key, model=ep.model, timeout=15.0)
    ok, msg = await client.probe_chat()
    ms = int((time.perf_counter() - started) * 1000)
    return {"ok": ok, "role": role, "provider_name": ep.provider_name, "model": ep.model, "latency_ms": ms, "dimensions": None, "message": msg}
