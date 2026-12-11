"""Optional Track B LLM client using lazy-imported litellm."""

import importlib
from collections.abc import AsyncIterator
from typing import Any

from app.llm.base import LLMChunk, LLMConfigurationError, LLMResponse, ToolCall
from app.llm.discovery import resolve_effective_api_key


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
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Perform async completion via litellm.acompletion."""
        litellm = _load_litellm()
        if not self.secret_val:
            raise LLMConfigurationError("LLM API key is not configured for LiteLLM.")

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "api_key": self.secret_val,
            "timeout": self.timeout,
        }
        if self.base_url:
            kwargs["api_base"] = self.base_url
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        try:
            resp = await litellm.acompletion(**kwargs)
        except Exception as exc:
            raise LLMConfigurationError(f"LiteLLM error: {exc}") from exc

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
        return LLMResponse(
            content=getattr(msg, "content", "") or "",
            tool_calls=parsed_tools,
            model=getattr(resp, "model", self.model),
        )

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        """Yield LLMChunk items using LiteLLM chat response."""
        response = await self.chat(messages=messages, tools=tools, temperature=temperature)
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
