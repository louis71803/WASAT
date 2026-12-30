"""Discord rapid burst message debouncer and deterministic multi-message merger."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger("channels.discord.debounce")

DEFAULT_MAX_BURST_MESSAGES = 5
DEFAULT_IMMEDIATE_LEN_THRESHOLD = 120
MAX_MERGED_ATTACHMENTS = 10


@dataclass(slots=True)
class BufferedDiscordMessage:
    """Single incoming Discord message buffered during a burst window."""

    message: Any
    clean_text: str
    attachments: list[Any] = field(default_factory=list)
    stickers: list[Any] = field(default_factory=list)


@dataclass(slots=True)
class MergedDiscordBurst:
    """Merged payload emitted once a Discord burst finishes or triggers fast-flush."""

    target_message: Any
    merged_text: str
    merged_attachments: list[Any]
    reference_message: Any | None = None
    stickers: list[Any] = field(default_factory=list)


def merge_discord_burst(
    messages: list[BufferedDiscordMessage],
    *,
    max_attachments: int = MAX_MERGED_ATTACHMENTS,
) -> MergedDiscordBurst:
    """Combine a non-empty burst into one message text, ordered attachments, stickers, and reply target."""
    if not messages:
        raise ValueError("Cannot merge an empty Discord message burst.")

    target_message = messages[-1].message
    merged_text = "\n".join(m.clean_text.strip() for m in messages if m.clean_text and m.clean_text.strip())

    merged_atts: list[Any] = []
    merged_stickers: list[Any] = []
    for item in messages:
        for att in item.attachments:
            if len(merged_atts) >= max_attachments:
                break
            merged_atts.append(att)
        for stk in item.stickers:
            if len(merged_stickers) >= max_attachments:
                break
            merged_stickers.append(stk)

    reference_message: Any | None = None
    for item in messages:
        if getattr(item.message, "reference", None) is not None:
            reference_message = item.message
            break

    return MergedDiscordBurst(
        target_message=target_message,
        merged_text=merged_text,
        merged_attachments=merged_atts,
        reference_message=reference_message,
        stickers=merged_stickers,
    )


class DiscordMessageDebouncer:
    """Per-(channel_id, author_id) debouncer that merges rapid short Discord messages into one turn."""

    def __init__(
        self,
        flush_callback: Callable[[MergedDiscordBurst], Awaitable[None]],
        *,
        max_burst_messages: int = DEFAULT_MAX_BURST_MESSAGES,
        immediate_len_threshold: int = DEFAULT_IMMEDIATE_LEN_THRESHOLD,
    ) -> None:
        self._flush_callback = flush_callback
        self._max_burst_messages = max(1, int(max_burst_messages))
        self._immediate_len_threshold = max(1, int(immediate_len_threshold))
        self._buffers: dict[tuple[str, str], list[BufferedDiscordMessage]] = {}
        self._timers: dict[tuple[str, str], asyncio.Task[None]] = {}

    async def _safe_flush(self, burst: MergedDiscordBurst) -> None:
        try:
            await self._flush_callback(burst)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Discord debounce flush failed")

    def _cancel_timer(self, key: tuple[str, str]) -> None:
        task = self._timers.pop(key, None)
        if task is not None and not task.done():
            task.cancel()

    async def _wait_and_flush(self, key: tuple[str, str], delay_sec: float) -> None:
        try:
            await asyncio.sleep(delay_sec)
        except asyncio.CancelledError:
            return
        self._timers.pop(key, None)
        batch = self._buffers.pop(key, [])
        if batch:
            await self._safe_flush(merge_discord_burst(batch))

    async def enqueue(
        self,
        key: tuple[str, str],
        item: BufferedDiscordMessage,
        *,
        debounce_ms: int = 2500,
    ) -> None:
        """Buffer an incoming Discord message and either flush immediately or reset the burst timer."""
        if not item.clean_text.strip() and not item.attachments and not item.stickers:
            return
        buf = self._buffers.setdefault(key, [])
        buf.append(item)
        self._cancel_timer(key)

        should_flush_now = (
            debounce_ms <= 0
            or len(item.clean_text.strip()) >= self._immediate_len_threshold
            or len(buf) >= self._max_burst_messages
        )
        if should_flush_now:
            batch = self._buffers.pop(key, [])
            if batch:
                await self._safe_flush(merge_discord_burst(batch))
            return

        delay_sec = max(0.005, float(debounce_ms) / 1000.0)
        self._timers[key] = asyncio.create_task(self._wait_and_flush(key, delay_sec))

    def cancel_all(self) -> None:
        """Cancel all pending debounce timers and clear buffers cleanly on bot shutdown."""
        for task in list(self._timers.values()):
            if not task.done():
                task.cancel()
        self._timers.clear()
        self._buffers.clear()


__all__ = [
    "DEFAULT_IMMEDIATE_LEN_THRESHOLD",
    "DEFAULT_MAX_BURST_MESSAGES",
    "BufferedDiscordMessage",
    "DiscordMessageDebouncer",
    "MergedDiscordBurst",
    "merge_discord_burst",
]
