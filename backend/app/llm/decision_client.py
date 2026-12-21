"""Native System One (/v1/systemone) async decision client and protocol auto-resolver."""

from __future__ import annotations

import time
from typing import Any, Literal
from urllib.parse import urlsplit

import aiosqlite
import httpx

from app.llm.discovery import resolve_effective_api_key
from app.llm.litellm_client import LiteLLMClient
from app.llm.openai_client import OpenAICompatibleClient

DecisionApiProtocol = Literal["auto", "systemone", "chat_json"]
EffectiveDecisionProtocol = Literal["systemone", "chat_json"]

_SYSTEMONE_MODEL_KEYWORDS: tuple[str, ...] = ("decision", "nimble", "systemone")
_UNSUPPORTED_CHAT_TOKENS: tuple[str, ...] = (
    "generatecontent", "not supported", "chat/completions", "systemone", "does not support",
)


class DecisionClientError(Exception):
    """Raised when a native /v1/systemone request fails or returns a malformed payload."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def resolve_decision_protocol(
    configured_protocol: str | None,
    model: str,
) -> EffectiveDecisionProtocol:
    """Resolve effective decision protocol from preference ('auto'|'systemone'|'chat_json') and model."""
    clean = (configured_protocol or "auto").strip().lower()
    if clean in ("systemone", "chat_json"):
        return clean  # type: ignore[return-value]
    model_lower = (model or "").strip().lower()
    return "systemone" if any(kw in model_lower for kw in _SYSTEMONE_MODEL_KEYWORDS) else "chat_json"


def normalize_systemone_url(base_url: str) -> str:
    """Normalize a provider base_url into its /systemone endpoint without duplicating /v1."""
    cleaned = (base_url or "").strip().rstrip("/") or "https://api.openai.com/v1"
    if cleaned.endswith("/systemone"):
        return cleaned
    if cleaned.endswith("/chat/completions"):
        cleaned = cleaned[: -len("/chat/completions")].rstrip("/")
    if urlsplit(cleaned).path in ("", "/"):
        return f"{cleaned}/v1/systemone"
    return f"{cleaned}/systemone"


def is_chat_completions_unsupported_error(exc_or_msg: str | Exception) -> bool:
    """Return True when a Chat Completions 400/404 error indicates a native Decision/System One model."""
    status_code = getattr(exc_or_msg, "status_code", None)
    msg = str(exc_or_msg).lower()
    is_400_or_404 = (status_code is not None and int(status_code) in (400, 404)) or "404" in msg or "400" in msg
    return is_400_or_404 and any(tok in msg for tok in _UNSUPPORTED_CHAT_TOKENS)


async def call_systemone(
    base_url: str,
    api_key: str,
    model: str,
    state: str,
    questions: dict[str, Any],
    timeout: float = 4.0,
) -> dict[str, Any]:
    """Call POST {base_url}/systemone and return the parsed 'answers' mapping."""
    clean_model = (model or "").strip()
    if not clean_model:
        raise DecisionClientError("Decision model is not configured.")
    effective_key = resolve_effective_api_key(base_url, api_key)
    if not effective_key:
        raise DecisionClientError("Decision API key is not configured for remote endpoint.")

    url = normalize_systemone_url(base_url)
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {effective_key}",
    }
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, headers=headers, json={"model": clean_model, "state": state, "questions": questions})
    except httpx.HTTPError as exc:
        raise DecisionClientError(f"Cannot reach System One endpoint {url}: {exc}") from exc

    if resp.status_code >= 400:
        snippet = resp.text.strip().replace("\n", " ")[:180]
        detail = f": {snippet}" if snippet else ""
        raise DecisionClientError(f"System One endpoint returned HTTP {resp.status_code}{detail}", status_code=resp.status_code)

    try:
        body = resp.json()
    except ValueError as exc:
        raise DecisionClientError("Invalid JSON returned from /systemone endpoint.") from exc
    answers = body.get("answers") if isinstance(body, dict) else None
    if not isinstance(answers, dict):
        raise DecisionClientError("System One response missing 'answers' object.")
    return answers


def _read_probe_probability(raw_answer: Any) -> float | None:
    if isinstance(raw_answer, (int, float)):
        return max(0.0, min(1.0, float(raw_answer)))
    if isinstance(raw_answer, dict):
        for key in ("noul", "probability", "true", "score"):
            val = raw_answer.get(key)
            if isinstance(val, (int, float)):
                return max(0.0, min(1.0, float(val)))
    return None


async def probe_systemone(
    base_url: str, api_key: str, model: str, timeout: float = 8.0,
) -> dict[str, Any]:
    """Run a single lightweight noul probe against POST {base_url}/systemone."""
    started = time.perf_counter()
    questions = {
        "is_expense": {
            "type": "noul",
            "instructions": "Does the text mention a spending expense?",
            "criteria": {"true": "Mentions a purchase or spending amount.", "false": "No spending or expense mentioned."},
        }
    }
    try:
        answers = await call_systemone(
            base_url=base_url, api_key=api_key, model=model,
            state="User said: Please log lunch 120 TWD with cash.", questions=questions, timeout=timeout,
        )
        ms = int((time.perf_counter() - started) * 1000)
        prob = _read_probe_probability(answers.get("is_expense")) if "is_expense" in answers else None
        if prob is None:
            return {"ok": False, "latency_ms": ms, "probability": None, "protocol": "systemone", "message": "System One probe returned unreadable 'is_expense' answer."}
        return {"ok": True, "latency_ms": ms, "probability": prob, "protocol": "systemone", "message": f"System One 就緒 (p={prob:.2f}) · {ms}ms"}
    except DecisionClientError as exc:
        return {"ok": False, "latency_ms": int((time.perf_counter() - started) * 1000), "probability": None, "protocol": "systemone", "message": exc.message}


async def probe_decision_role_endpoint(db: aiosqlite.Connection, ep: Any) -> dict[str, Any]:
    """Probe the decision role using System One or Chat JSON (with auto fallback on 404/400)."""
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'decision_api_protocol'")).fetchone()
    raw_proto = str(row["value"]).strip().lower() if row and str(row["value"]).strip() else "auto"
    if resolve_decision_protocol(raw_proto, ep.model) == "systemone":
        res = await probe_systemone(ep.base_url, ep.api_key, ep.model, timeout=8.0)
        return {
            "ok": bool(res["ok"]), "role": "decision", "provider_name": ep.provider_name,
            "model": ep.model, "latency_ms": int(res["latency_ms"]), "dimensions": None, "message": str(res["message"]),
        }

    started = time.perf_counter()
    client = (
        LiteLLMClient(model=ep.model, raw_secret=ep.api_key, base_url=ep.base_url, timeout=15.0)
        if ep.provider_mode == "litellm"
        else OpenAICompatibleClient(base_url=ep.base_url, raw_secret=ep.api_key, model=ep.model, timeout=15.0)
    )
    ok, msg = await client.probe_chat()
    ms = int((time.perf_counter() - started) * 1000)
    if not ok and raw_proto == "auto" and is_chat_completions_unsupported_error(msg):
        fb = await probe_systemone(ep.base_url, ep.api_key, ep.model, timeout=8.0)
        if fb["ok"]:
            return {
                "ok": True, "role": "decision", "provider_name": ep.provider_name,
                "model": ep.model, "latency_ms": int(fb["latency_ms"]), "dimensions": None,
                "message": f"{fb['message']}（已自動改走 System One，建議切換協議為 System One）",
            }
    return {"ok": ok, "role": "decision", "provider_name": ep.provider_name, "model": ep.model, "latency_ms": ms, "dimensions": None, "message": msg}
