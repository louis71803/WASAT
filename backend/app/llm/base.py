"""LLMClient Protocol and unified Message, ToolCall, LLMResponse, and LLMChunk models."""

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol


class LLMConfigurationError(Exception):
    """Raised when LLM API key is missing or optional litellm package is not installed."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(slots=True)
class ToolCall:
    """Unified representation of an LLM tool/function call."""

    id: str
    name: str
    arguments_json: str


@dataclass(slots=True)
class LLMResponse:
    """Unified non-streaming response from an LLM provider."""

    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str = ""


@dataclass(slots=True)
class LLMChunk:
    """Unified streaming chunk from an LLM provider."""

    delta_text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str | None = None


class LLMClient(Protocol):
    """Protocol implemented by both OpenAICompatibleClient and LiteLLMClient."""

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Execute a complete chat completion request."""
        ...

    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]:
        """Stream chat completion chunks asynchronously."""
        ...

    async def test_connection(self) -> tuple[bool, str]:
        """Verify provider connectivity and return (ok, message)."""
        ...
