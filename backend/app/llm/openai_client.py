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
from app.llm.text_utils import (
    is_temperature_unsupported_error,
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
    ) -> LLMResponse:
        """Perform non-streaming chat completion with temperature fallback and <think> stripping."""
        client = self._get_sdk_client()
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": serialize_messages(messages),
            "temperature": temperature,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        try:
            resp = await client.chat.completions.create(**kwargs)
        except OpenAIError as exc:
            if "temperature" in kwargs and is_temperature_unsupported_error(exc):
                logger.info("Model '%s' rejected temperature parameter; retrying without it.", self.model)
                kwargs.pop("temperature", None)
                try:
                    resp = await client.chat.completions.create(**kwargs)
                except OpenAIError as retry_exc:
                    raise LLMConfigurationError(f"OpenAI SDK error: {retry_exc}") from retry_exc
            else:
                raise LLMConfigurationError(f"OpenAI SDK error: {exc}") from exc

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
    ) -> AsyncIterator[LLMChunk]:
        """Yield LLMChunk items from chat completion stream."""
        response = await self.chat(messages=messages, tools=tools, temperature=temperature)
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
