"""Default Track A LLM client using the official openai AsyncOpenAI SDK."""

import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any

from openai import AsyncOpenAI, OpenAIError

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
    probe_models_endpoint,
    probe_openai_chat_model,
    strip_think_tags,
)

logger = logging.getLogger("llm.openai_client")


class OpenAICompatibleClient:
    """Beginner-friendly OpenAI-compatible client (OpenAI, DeepSeek, Gemini, Ollama, LiteLLM Proxy)."""

    def __init__(
        self,
        base_url: str,
        raw_secret: str,
        model: str,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/") or "https://api.openai.com/v1"
        self.secret_val = resolve_effective_api_key(self.base_url, raw_secret)
        self.model = model.strip() or "gpt-4o-mini"
        self.timeout = timeout

    def _get_sdk_client(self) -> AsyncOpenAI:
        if not self.secret_val:
            raise LLMConfigurationError("LLM API key is not configured.")
        return AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.secret_val,
            timeout=self.timeout,
        )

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
        """Perform non-streaming chat completion with 400 param fallback, cache, and <think> stripping."""
        client = self._get_sdk_client()
        blocked = get_unsupported_sampling_params(self.base_url, self.model)
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": serialize_messages(messages),
        }
        if "temperature" not in blocked:
            kwargs["temperature"] = temperature
        if top_p is not None and "top_p" not in blocked:
            kwargs["top_p"] = top_p
        if presence_penalty is not None and "presence_penalty" not in blocked:
            kwargs["presence_penalty"] = presence_penalty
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
                resp = await client.chat.completions.create(**kwargs)
                break
            except OpenAIError as exc:
                bad_sampling = [p for p in detect_unsupported_sampling_params(exc) if p in kwargs]
                if bad_sampling:
                    mark_unsupported_sampling_params(self.base_url, self.model, bad_sampling)
                    for param_name in bad_sampling:
                        kwargs.pop(param_name, None)
                    logger.info(
                        "Model '%s' rejected sampling params %s; cached and retrying.",
                        self.model,
                        bad_sampling,
                    )
                    continue
                if "max_tokens" in kwargs and is_max_tokens_unsupported_error(exc):
                    logger.info("Model '%s' rejected max_tokens; retrying with max_completion_tokens.", self.model)
                    tok_val = kwargs.pop("max_tokens")
                    kwargs["max_completion_tokens"] = tok_val
                    continue
                if "response_format" in kwargs and is_response_format_unsupported_error(exc):
                    logger.info("Model '%s' rejected response_format; retrying without it.", self.model)
                    kwargs.pop("response_format", None)
                    continue
                raise LLMConfigurationError(f"OpenAI SDK error: {exc}") from exc
        assert resp is not None

        choice = resp.choices[0].message
        parsed_tools: list[ToolCall] = []
        if choice.tool_calls:
            for tc in choice.tool_calls:
                fn = getattr(tc, "function", None)
                if fn is not None:
                    parsed_tools.append(
                        ToolCall(
                            id=tc.id,
                            name=fn.name,
                            arguments_json=fn.arguments or "{}",
                        )
                    )
        raw_content = choice.content or ""
        cleaned_content = strip_think_tags(raw_content)
        if not cleaned_content and not parsed_tools:
            logger.warning("LLM '%s' returned empty content with no tool_calls (raw_len=%d).", self.model, len(raw_content))
        return LLMResponse(
            content=cleaned_content,
            tool_calls=parsed_tools,
            model=resp.model or self.model,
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
        """Yield LLMChunk items from chat completion stream."""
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
        """Probe the OpenAI-compatible /models endpoint (supports keyless local endpoints)."""
        return await probe_models_endpoint(self.base_url, self.secret_val, self.model)

    async def probe_chat(self) -> tuple[bool, str]:
        """Execute a lightweight real chat completion probe to verify model availability."""
        return await probe_openai_chat_model(self.base_url, self.secret_val, self.model)
