"""LLMClient Protocol and unified Message, ToolCall, LLMResponse, and LLMChunk models."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


class LLMConfigurationError(Exception):
    """Raised when LLM API key is missing or optional litellm package is not installed."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(slots=True)
class Message:
    """Unified chat message with optional OpenAI-compatible multimodal content_parts."""

    role: str
    content: str = ""
    content_parts: list[dict[str, Any]] | None = None
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None
    name: str | None = None

    def to_payload(self) -> dict[str, Any]:
        """Serialize into an OpenAI-compatible message dictionary."""
        payload: dict[str, Any] = {
            "role": self.role,
            "content": self.content_parts if self.content_parts else self.content,
        }
        if self.tool_calls is not None:
            payload["tool_calls"] = self.tool_calls
        if self.tool_call_id is not None:
            payload["tool_call_id"] = self.tool_call_id
        if self.name is not None:
            payload["name"] = self.name
        return payload


def serialize_messages(messages: Sequence[dict[str, Any] | Message]) -> list[dict[str, Any]]:
    """Normalize Message dataclasses and dicts (with optional content_parts) into API payloads."""
    serialized: list[dict[str, Any]] = []
    for item in messages:
        if isinstance(item, Message):
            serialized.append(item.to_payload())
            continue
        if "content_parts" in item:
            copy = {k: v for k, v in item.items() if k != "content_parts"}
            parts = item.get("content_parts")
            if parts:
                copy["content"] = parts
            serialized.append(copy)
        else:
            serialized.append(item)
    return serialized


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
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        *,
        top_p: float | None = None,
        presence_penalty: float | None = None,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> LLMResponse:
        """Execute a complete chat completion request."""
        ...

    def stream_chat(
        self,
        messages: Sequence[dict[str, Any] | Message],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.7,
        *,
        top_p: float | None = None,
        presence_penalty: float | None = None,
    ) -> AsyncIterator[LLMChunk]:
        """Stream chat completion chunks asynchronously."""
        ...

    async def test_connection(self) -> tuple[bool, str]:
        """Verify provider connectivity and return (ok, message)."""
        ...
