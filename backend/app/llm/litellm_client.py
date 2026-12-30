"""Optional Track B LLM client using lazy-imported litellm."""

import importlib
import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any

from app.llm.base import (
    LLMChunk,
    LLMConfigurationError,
    LLMResponse,
    Message,
    ToolCall,
    serialize_messages,
)
from app.llm.discovery import resolve_effective_api_key
from app.llm.sampling import (
    detect_unsupported_sampling_params,
    get_unsupported_sampling_params,
    mark_unsupported_sampling_params,
)
from app.llm.text_utils import (
    is_max_tokens_unsupported_error,
    is_response_format_unsupported_error,
    strip_think_tags,
)

logger = logging.getLogger("llm.litellm_client")


def _load_litellm() -> Any:
    """Lazy-load litellm so missing optional dependency never crashes backend startup."""
    try:
        return importlib.import_module("litellm")
    except ImportError as exc:
        raise LLMConfigurationError(
            "Optional package 'litellm' is not installed. "
            "Install it via `pip install -r backend/requirements-optional.txt` "
            "or switch llm_provider_mode to 'openai_compatible'."
        ) from exc


class LiteLLMClient:
    """Advanced multi-provider LLM client backed by LiteLLM."""

    def __init__(
        self,
        model: str,
        raw_secret: str = "",
        base_url: str = "",
        timeout: float = 30.0,
        *,
        api_key: str = "",
    ) -> None:
        self.model = model.strip() or "gpt-4o-mini"
        self.base_url = base_url.strip()
        effective = raw_secret or api_key
        self.secret_val = (
            resolve_effective_api_key(self.base_url, effective)
            if self.base_url
            else effective.strip()
        )
        self.timeout = timeout

    async def chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        *,
        top_p: float | None = None,
        presence_penalty: float | None = None,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        """Perform async completion via litellm.acompletion with 400 sampling cache."""
        litellm = _load_litellm()
        if not self.secret_val:
            raise LLMConfigurationError("LLM API key is not configured for LiteLLM.")

        blocked = get_unsupported_sampling_params(self.base_url, self.model)
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": serialize_messages(messages),
            "api_key": self.secret_val,
            "timeout": self.timeout,
        }
        if "temperature" not in blocked:
            kwargs["temperature"] = temperature
        if top_p is not None and "top_p" not in blocked:
            kwargs["top_p"] = top_p
        if presence_penalty is not None and "presence_penalty" not in blocked:
            kwargs["presence_penalty"] = presence_penalty
        if self.base_url:
            kwargs["api_base"] = self.base_url
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        if response_format is not None:
            kwargs["response_format"] = response_format

        resp: Any = None
        for _ in range(5):
            try:
                resp = await litellm.acompletion(**kwargs)
                break
            except Exception as exc:
                bad_sampling = [p for p in detect_unsupported_sampling_params(exc) if p in kwargs]
                if bad_sampling:
                    mark_unsupported_sampling_params(self.base_url, self.model, bad_sampling)
                    for param_name in bad_sampling:
                        kwargs.pop(param_name, None)
                    continue
                if "max_tokens" in kwargs and is_max_tokens_unsupported_error(exc):
                    tok_val = kwargs.pop("max_tokens")
                    kwargs["max_completion_tokens"] = tok_val
                    continue
                if "response_format" in kwargs and is_response_format_unsupported_error(exc):
                    kwargs.pop("response_format", None)
                    continue
                raise LLMConfigurationError(f"LiteLLM error: {exc}") from exc
        assert resp is not None

        msg = resp.choices[0].message
        parsed_tools: list[ToolCall] = []
        raw_tcs = getattr(msg, "tool_calls", None) or []
        for tc in raw_tcs:
            fn = getattr(tc, "function", None)
            if fn is not None:
                parsed_tools.append(
                    ToolCall(
                        id=str(getattr(tc, "id", "")),
                        name=str(getattr(fn, "name", "")),
                        arguments_json=str(getattr(fn, "arguments", "{}")),
                    )
                )
        raw_content = str(getattr(msg, "content", "") or "")
        cleaned_content = strip_think_tags(raw_content)
        if not cleaned_content and not parsed_tools:
            logger.warning("LiteLLM '%s' returned empty content with no tool_calls.", self.model)
        return LLMResponse(
            content=cleaned_content,
            tool_calls=parsed_tools,
            model=getattr(resp, "model", self.model),
        )

    async def stream_chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        *,
        top_p: float | None = None,
        presence_penalty: float | None = None,
    ) -> AsyncIterator[LLMChunk]:
        """Yield LLMChunk items using LiteLLM chat response."""
        response = await self.chat(
            messages=messages,
            tools=tools,
            temperature=temperature,
            top_p=top_p,
            presence_penalty=presence_penalty,
        )
        if response.content:
            yield LLMChunk(delta_text=response.content, finish_reason=None)
        yield LLMChunk(
            delta_text="",
            tool_calls=response.tool_calls,
            finish_reason="tool_calls" if response.tool_calls else "stop",
        )

    async def test_connection(self) -> tuple[bool, str]:
        """Verify that litellm is installed and credentials are set."""
        try:
            _load_litellm()
        except LLMConfigurationError as exc:
            return False, exc.message

        if not self.secret_val:
            return False, "LLM API key is not configured."
        return True, f"LiteLLM ready (model: {self.model})"

    async def probe_chat(self) -> tuple[bool, str]:
        """Execute a lightweight real chat completion via LiteLLM to verify model availability."""
        ok, msg = await self.test_connection()
        if not ok:
            return False, msg
        litellm = _load_litellm()
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": "hi"}],
            "max_tokens": 8,
            "api_key": self.secret_val,
            "timeout": min(15.0, self.timeout),
        }
        if self.base_url:
            kwargs["api_base"] = self.base_url
        try:
            await litellm.acompletion(**kwargs)
            return True, f"LiteLLM model '{self.model}' chat probe succeeded."
        except Exception as exc:  # noqa: BLE001 — LiteLLM wraps arbitrary provider errors
            return False, f"LiteLLM chat probe failed: {exc}"
