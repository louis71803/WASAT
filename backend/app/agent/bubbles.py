"""Defensive echoed timestamp stripping and code-block-safe multi-bubble splitter."""

import re

# Matches one or more leading [MM/DD HH:MM] timestamps echoed by LLMs
_LEADING_TS_RE = re.compile(r"^(?:\s*\[\d{1,2}/\d{1,2}\s+\d{1,2}:\d{2}\]\s*)+")
_BUBBLE_SEP = "|||"


def strip_echoed_timestamps(text: str) -> str:
    """Strip any leading [MM/DD HH:MM] timestamps echoed by the LLM at start of text or bubbles."""
    if not text:
        return ""
    cleaned = _LEADING_TS_RE.sub("", text).strip()
    if _BUBBLE_SEP not in cleaned:
        return cleaned
    # Also defensively strip timestamps right after ||| if model echoed them per bubble
    segments = split_preserving_code_blocks(cleaned)
    normalized = [_LEADING_TS_RE.sub("", seg).strip() for seg in segments]
    return f" {_BUBBLE_SEP} ".join(seg for seg in normalized if seg)


def restore_bubble_separators_for_history(text: str) -> str:
    """Replace ||| separators outside code blocks with newlines before feeding history back to LLM."""
    if not text or _BUBBLE_SEP not in text:
        return text
    segments = split_preserving_code_blocks(text)
    return "\n".join(seg.strip() for seg in segments if seg.strip())


def split_preserving_code_blocks(text: str) -> list[str]:
    """Split text by '|||' while never splitting inside fenced ``` code blocks."""
    parts: list[str] = []
    buf: list[str] = []
    in_fence = False
    i = 0
    length = len(text)

    while i < length:
        if text.startswith("```", i):
            in_fence = not in_fence
            buf.append("```")
            i += 3
            continue
        if not in_fence and text.startswith(_BUBBLE_SEP, i):
            parts.append("".join(buf))
            buf = []
            i += len(_BUBBLE_SEP)
            continue
        buf.append(text[i])
        i += 1

    parts.append("".join(buf))
    return parts


def split_into_bubbles(
    text: str,
    *,
    enabled: bool = True,
    max_bubbles: int = 5,
) -> list[str]:
    """Split an assistant reply into natural chat bubbles safely respecting code fences."""
    cleaned = strip_echoed_timestamps(text)
    if not cleaned:
        return []

    raw_parts = [p.strip() for p in split_preserving_code_blocks(cleaned) if p.strip()]
    if not raw_parts:
        return []

    if not enabled:
        return ["\n\n".join(raw_parts)]

    cap = max(1, max_bubbles)
    if len(raw_parts) <= cap:
        return raw_parts

    head = raw_parts[: cap - 1]
    tail = "\n\n".join(raw_parts[cap - 1 :])
    return [*head, tail]
