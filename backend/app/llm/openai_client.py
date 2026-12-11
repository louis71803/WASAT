"""Default Track A LLM client using the official openai AsyncOpenAI SDK."""

from collections.abc import AsyncIterator
from typing import Any

import httpx
from openai import AsyncOpenAI, OpenAIError

from app.llm.base import LLMChunk, LLMConfigurationError, LLMResponse, ToolCall


class OpenAICompatibleClient:
    """Beginner-friendly OpenAI-compatible client (OpenAI, DeepSeek, Gemini, Ollama)."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self.api_key = api_key.strip()
        self.model = model.strip() or "gpt-4o-mini"
        self.timeout = timeout

    def _get_sdk_client(self) -> AsyncOpenAI:
        if not self.api_key:
            raise LLMConfigurationError("LLM API key is not configured.")
        return AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            timeout=self.timeout,
        )

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Perform non-streaming chat completion with optional tool definitions."""
        client = self._get_sdk_client()
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        try:
            resp = await client.chat.completions.create(**kwargs)
        except OpenAIError as exc:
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
        return LLMResponse(
            content=choice.content or "",
            tool_calls=parsed_tools,
            model=resp.model or self.model,
        )

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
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
        """Probe the OpenAI-compatible /models endpoint."""
        if not self.api_key:
            return False, "LLM API key is not configured."
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            async with httpx.AsyncClient(timeout=8.0) as http_client:
                resp = await http_client.get(f"{self.base_url}/models", headers=headers)
            if resp.status_code == 200:
                return True, f"Connected to OpenAI-compatible endpoint (model: {self.model})"
            return False, f"LLM endpoint returned HTTP {resp.status_code}"
        except httpx.HTTPError as exc:
            return False, f"LLM endpoint unreachable: {exc}"
