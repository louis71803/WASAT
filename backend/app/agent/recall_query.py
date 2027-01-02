"""Subquery extraction for multi-line burst messages to prevent embedding vector dilution."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, TypeVar

from app.agent.turn_locks import has_recall_backref_cue

MIN_SUBQUERY_LEN = 4
_QUESTION_MARKERS = ("?", "？")


class _ScoredHit(Protocol):
    source_type: str
    source_id: int
    similarity: float


_HitT = TypeVar("_HitT", bound=_ScoredHit)


def merge_highest_score_hits(batches: Iterable[list[_HitT]]) -> list[_HitT]:
    """Deduplicate vector hits across subqueries by (source_type, source_id), keeping max similarity."""
    best: dict[tuple[str, int], _HitT] = {}
    for batch in batches:
        for hit in batch:
            key = (hit.source_type, hit.source_id)
            prev = best.get(key)
            if prev is None or hit.similarity > prev.similarity:
                best[key] = hit
    return sorted(best.values(), key=lambda h: h.similarity, reverse=True)


def _is_question_line(line: str) -> bool:
    return any(mark in line for mark in _QUESTION_MARKERS)


def extract_recall_subqueries(user_message: str, max_queries: int = 3) -> list[str]:
    """Split multi-line burst messages into focused subqueries + full text (single-line stays 1 query).

    - Single-line messages return ``[cleaned]`` so single-turn calls incur zero extra overhead.
    - Multi-line messages (>= 2 non-empty lines) prioritize question / recall-backref lines,
      then boundary (first/last) lines, and always include the full merged message for global context.
    """
    cleaned = (user_message or "").strip()
    if not cleaned:
        return []
    cap = max(1, int(max_queries))
    raw_lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    if len(raw_lines) <= 1 or cap == 1:
        return [cleaned]

    focused: list[str] = []

    def _add(candidate: str) -> None:
        norm = candidate.strip()
        if len(norm) >= MIN_SUBQUERY_LEN and norm != cleaned and norm not in focused:
            focused.append(norm)

    # 1. Highest priority: lines with explicit recall cues or question marks
    for ln in raw_lines:
        if has_recall_backref_cue(ln) or _is_question_line(ln):
            _add(ln)

    # 2. Next priority: first and last substantial lines (opening topic / closing ask)
    _add(raw_lines[0])
    _add(raw_lines[-1])

    # Reserve 1 slot for the full merged message so holistic meaning is never lost
    selected_focused = focused[: max(0, cap - 1)]
    queries = [*selected_focused, cleaned]
    return queries[:cap]


def resolve_recall_query_text(user_message: str, bound_attachments: Iterable[object]) -> str:
    """Resolve the recall query from user text or fallback to the first attachment excerpt."""
    base = (user_message or "").strip()
    if base:
        return base
    for att in bound_attachments:
        txt = getattr(att, "extracted_text", None)
        if isinstance(txt, str) and txt.strip():
            return txt[:200]
    return ""


__all__ = [
    "MIN_SUBQUERY_LEN",
    "extract_recall_subqueries",
    "merge_highest_score_hits",
    "resolve_recall_query_text",
]
