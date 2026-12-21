"""Shared LLM response sanitization, reasoning-model helpers, and live chat probe."""

import re
from typing import Any

import httpx

from app.llm.base import LLMConfigurationError
from app.llm.discovery import is_local_endpoint, normalize_models_url

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_UNCLOSED_THINK_RE = re.compile(r"<think>.*\Z", re.DOTALL | re.IGNORECASE)


def strip_think_tags(text: str) -> str:
    """Remove <think>...</think> reasoning blocks without harming normal reply content."""
    if not text or "<think" not in text.lower():
        return text
    cleaned = _THINK_BLOCK_RE.sub("", text)
    if "<think" in cleaned.lower():
        cleaned = _UNCLOSED_THINK_RE.sub("", cleaned)
    return cleaned.strip()


def is_temperature_unsupported_error(exc: Exception) -> bool:
    """Return True when an HTTP 400 error indicates the model rejects the temperature parameter."""
    status_code = getattr(exc, "status_code", None)
    msg = str(exc).lower()
    if status_code is not None and int(status_code) != 400:
        return False
    return "temperature" in msg and any(
        tok in msg for tok in ("unsupported", "not supported", "invalid", "does not support", "cannot be")
    )


def is_max_tokens_unsupported_error(exc: Exception) -> bool:
    """Return True when an HTTP 400 error requires max_completion_tokens instead of max_tokens."""
    status_code = getattr(exc, "status_code", None)
    msg = str(exc).lower()
    if status_code is not None and int(status_code) != 400:
        return False
    return "max_completion_tokens" in msg or (
        "max_tokens" in msg
        and any(tok in msg for tok in ("unsupported", "not supported", "invalid", "use max_completion_tokens"))
    )


def is_response_format_unsupported_error(exc: Exception) -> bool:
    """Return True when an HTTP 400 error indicates the model/proxy rejects response_format."""
    status_code = getattr(exc, "status_code", None)
    msg = str(exc).lower()
    if status_code is not None and int(status_code) != 400:
        return False
    return "response_format" in msg and any(
        tok in msg for tok in ("unsupported", "not supported", "invalid", "does not support", "unknown")
    )


def normalize_chat_completions_url(base_url: str) -> str:
    """Build the OpenAI-compatible POST /chat/completions endpoint URL from base_url."""
    cleaned = base_url.strip().rstrip("/") or "https://api.openai.com/v1"
    if cleaned.endswith("/chat/completions"):
        return cleaned
    if not cleaned.endswith("/v1") and is_local_endpoint(cleaned) and ":11434" in cleaned:
        cleaned = f"{cleaned}/v1"
    return f"{cleaned}/chat/completions"


async def probe_openai_chat_model(
    base_url: str,
    api_key: str,
    model: str,
    *,
    timeout: float = 15.0,
) -> tuple[bool, str]:
    """Send a minimal real chat completion probe to verify endpoint + model work end-to-end."""
    if not api_key:
        return False, "LLM API key is not configured."
    if not model.strip():
        return False, "Model name is not configured."

    url = normalize_chat_completions_url(base_url)
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 8,
    }
    try:
        async with httpx.AsyncClient(timeout=timeout) as http_client:
            resp = await http_client.post(url, headers=headers, json=payload)
            if resp.status_code == 400 and "max_completion_tokens" in resp.text.lower():
                payload.pop("max_tokens", None)
                payload["max_completion_tokens"] = 8
                resp = await http_client.post(url, headers=headers, json=payload)
        if resp.status_code == 200:
            return True, f"Model '{model}' chat probe succeeded."
        detail = resp.text.strip()[:160]
        return False, f"Chat probe failed (HTTP {resp.status_code}): {detail}"
    except httpx.HTTPError as exc:
        return False, f"LLM endpoint unreachable: {exc}"


async def probe_models_endpoint(base_url: str, api_key: str, model: str) -> tuple[bool, str]:
    """Probe GET /models endpoint for general provider connectivity checks."""
    if not api_key:
        return False, "LLM API key is not configured."
    models_url = normalize_models_url(base_url)
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        async with httpx.AsyncClient(timeout=8.0) as http_client:
            resp = await http_client.get(models_url, headers=headers)
        if resp.status_code == 200:
            return True, f"Connected to endpoint (model: {model})"
        return False, f"LLM endpoint returned HTTP {resp.status_code}"
    except httpx.HTTPError as exc:
        return False, f"LLM endpoint unreachable: {exc}"


__all__ = [
    "LLMConfigurationError",
    "is_max_tokens_unsupported_error",
    "is_response_format_unsupported_error",
    "is_temperature_unsupported_error",
    "normalize_chat_completions_url",
    "probe_models_endpoint",
    "probe_openai_chat_model",
    "strip_think_tags",
]
