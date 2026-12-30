"""Three-tier dynamic sampling profiles, HTTP 400 capability cache, and Mock-safe forwarding."""

from __future__ import annotations

import inspect
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal

SamplingTier = Literal["tool_decision", "tool_wrapup", "casual_chat", "balanced_default"]

_REJECTION_MARKERS = (
    "unsupported",
    "not supported",
    "does not support",
    "only the default",
    "not allowed",
    "invalid",
    "cannot be",
    "unknown",
    "unrecognized",
    "extra_forbidden",
)
_BOTH_TEMP_TOP_P_MARKERS = (
    "cannot both be specified",
    "temperature and top_p",
    "top_p and temperature",
    "mutually exclusive",
)

_UNSUPPORTED_SAMPLING_CACHE: dict[tuple[str, str], set[str]] = {}


@dataclass(frozen=True, slots=True)
class SamplingProfile:
    """Sampling parameters selected for a single Agent loop step."""

    tier: SamplingTier
    temperature: float
    top_p: float | None = None
    presence_penalty: float | None = None


def select_turn_sampling_profile(
    *,
    step: int,
    used_tools_count: int,
    active_action_domains_count: int,
    decision_routed: bool,
) -> SamplingProfile:
    """Select sampling tier: tool_wrapup / casual_chat / tool_decision / balanced_default."""
    if used_tools_count > 0:
        return SamplingProfile(tier="tool_wrapup", temperature=0.75, top_p=0.9, presence_penalty=None)
    if step == 0 or used_tools_count == 0:
        if decision_routed and active_action_domains_count == 0:
            return SamplingProfile(tier="casual_chat", temperature=0.95, top_p=0.95, presence_penalty=0.3)
        if decision_routed and active_action_domains_count > 0:
            return SamplingProfile(tier="tool_decision", temperature=0.45, top_p=None, presence_penalty=None)
    return SamplingProfile(tier="balanced_default", temperature=0.70, top_p=None, presence_penalty=None)


def _normalize_cache_key(base_url: str, model: str) -> tuple[str, str]:
    return (base_url.strip().rstrip("/").lower(), model.strip().lower())


def get_unsupported_sampling_params(base_url: str, model: str) -> set[str]:
    """Return cached unsupported sampling parameter names for (base_url, model)."""
    return set(_UNSUPPORTED_SAMPLING_CACHE.get(_normalize_cache_key(base_url, model), set()))


def mark_unsupported_sampling_params(
    base_url: str,
    model: str,
    params: Iterable[str],
) -> None:
    """Record unsupported sampling parameter names in memory to skip future 400 retries."""
    valid = {p for p in params if p in ("temperature", "top_p", "presence_penalty")}
    if not valid:
        return
    key = _normalize_cache_key(base_url, model)
    _UNSUPPORTED_SAMPLING_CACHE.setdefault(key, set()).update(valid)


def clear_sampling_capability_cache() -> None:
    """Clear the in-memory unsupported sampling parameter cache (used by test isolation)."""
    _UNSUPPORTED_SAMPLING_CACHE.clear()


def detect_unsupported_sampling_params(exc: Exception) -> set[str]:
    """Inspect an HTTP 400 error and return rejected sampling parameter names."""
    status_code = getattr(exc, "status_code", None)
    if status_code is not None and int(status_code) != 400:
        return set()

    msg = str(exc).lower()
    found: set[str] = set()
    has_rejection = any(tok in msg for tok in _REJECTION_MARKERS)

    both_conflict = any(tok in msg for tok in _BOTH_TEMP_TOP_P_MARKERS) or (
        "temperature" in msg
        and "top_p" in msg
        and any(tok in msg for tok in ("both", "either", "only one", "conflict"))
    )
    if both_conflict:
        found.add("top_p")
    elif "temperature" in msg and has_rejection:
        found.add("temperature")

    if "top_p" in msg and has_rejection:
        found.add("top_p")
    if "presence_penalty" in msg and has_rejection:
        found.add("presence_penalty")
    return found


def build_supported_sampling_kwargs(callable_fn: Any, profile: SamplingProfile) -> dict[str, Any]:
    """Return only the sampling kwargs accepted by callable_fn's signature (Mock-safe)."""
    try:
        sig = inspect.signature(callable_fn)
    except (TypeError, ValueError):
        return {"temperature": profile.temperature}

    params = sig.parameters
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    kwargs: dict[str, Any] = {}
    if has_var_kw or "temperature" in params:
        kwargs["temperature"] = profile.temperature
    if profile.top_p is not None and (has_var_kw or "top_p" in params):
        kwargs["top_p"] = profile.top_p
    if profile.presence_penalty is not None and (has_var_kw or "presence_penalty" in params):
        kwargs["presence_penalty"] = profile.presence_penalty
    return kwargs
