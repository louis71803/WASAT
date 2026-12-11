"""Model discovery (/v1/models), local no-key helper, and LiteLLM YAML parser."""

from typing import Any
from urllib.parse import urlparse

import httpx
import yaml

from app.llm.base import LLMConfigurationError

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0", "host.docker.internal"}


def is_local_endpoint(base_url: str) -> bool:
    """Return True if base_url points to a local or Docker host endpoint."""
    cleaned = base_url.strip()
    if not cleaned:
        return False
    parsed = urlparse(cleaned if "://" in cleaned else f"http://{cleaned}")
    host = (parsed.hostname or "").lower()
    return host in LOCAL_HOSTS


def resolve_effective_api_key(base_url: str, api_key: str) -> str:
    """Return api_key, or 'local-no-key' placeholder when targeting a local endpoint."""
    cleaned_key = api_key.strip()
    if cleaned_key:
        return cleaned_key
    if is_local_endpoint(base_url):
        return "local-no-key"
    return ""


def normalize_models_url(base_url: str) -> str:
    """Normalize a provider base_url into its /models endpoint URL."""
    cleaned = base_url.strip().rstrip("/")
    if not cleaned:
        cleaned = "https://api.openai.com/v1"
    if cleaned.endswith("/models"):
        return cleaned
    if not cleaned.endswith("/v1") and is_local_endpoint(cleaned) and ":11434" in cleaned:
        cleaned = f"{cleaned}/v1"
    return f"{cleaned}/models"


async def fetch_openai_models(
    base_url: str,
    raw_secret: str = "",
    timeout: float = 8.0,
) -> list[str]:
    """Fetch available model IDs from GET {base_url}/models (OpenAI, Ollama, LiteLLM Proxy)."""
    effective_key = resolve_effective_api_key(base_url, raw_secret)
    if not effective_key:
        raise LLMConfigurationError("LLM API key is not configured for remote endpoint.")

    models_url = normalize_models_url(base_url)
    headers: dict[str, str] = {"Accept": "application/json"}
    if effective_key != "local-no-key":
        headers["Authorization"] = f"Bearer {effective_key}"
    else:
        headers["Authorization"] = "Bearer local-no-key"

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(models_url, headers=headers)
    except httpx.HTTPError as exc:
        raise LLMConfigurationError(f"Cannot reach LLM endpoint {models_url}: {exc}") from exc

    if resp.status_code >= 400:
        raise LLMConfigurationError(
            f"LLM /models endpoint returned HTTP {resp.status_code} at {models_url}"
        )

    try:
        payload = resp.json()
    except ValueError as exc:
        raise LLMConfigurationError("Invalid JSON returned from /models endpoint.") from exc

    models: list[str] = []
    if isinstance(payload, dict):
        raw_data = payload.get("data") or payload.get("models") or []
        if isinstance(raw_data, list):
            for item in raw_data:
                if isinstance(item, dict):
                    mid = str(item.get("id") or item.get("name") or "").strip()
                    if mid and mid not in models:
                        models.append(mid)
                elif isinstance(item, str) and item.strip():
                    models.append(item.strip())
    return models


def parse_litellm_yaml(yaml_text: str) -> tuple[list[str], str | None]:
    """Safely parse LiteLLM config.yaml and extract model_name list and optional master_key."""
    try:
        doc: Any = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML syntax: {exc}") from exc

    if not isinstance(doc, dict):
        raise TypeError("LiteLLM YAML root must be a mapping containing 'model_list'.")

    raw_list = doc.get("model_list")
    if not isinstance(raw_list, list) or not raw_list:
        raise TypeError("No non-empty 'model_list' found in LiteLLM YAML.")

    models: list[str] = []
    for entry in raw_list:
        if not isinstance(entry, dict):
            continue
        m_name = str(entry.get("model_name") or "").strip()
        if not m_name:
            litellm_params = entry.get("litellm_params")
            if isinstance(litellm_params, dict):
                m_name = str(litellm_params.get("model") or "").strip()
        if m_name and m_name not in models:
            models.append(m_name)

    if not models:
        raise ValueError("Could not extract any 'model_name' entries from 'model_list'.")

    master_key: str | None = None
    general_settings = doc.get("general_settings")
    if isinstance(general_settings, dict):
        mk = general_settings.get("master_key")
        if isinstance(mk, str) and mk.strip() and not mk.strip().startswith("os.environ/"):
            master_key = mk.strip()

    return models, master_key
