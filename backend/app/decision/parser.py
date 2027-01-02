"""Defensive JSON parser and domain/category normalizer for M14B Decision models."""

from __future__ import annotations

import json
import re
from typing import Any

from app.decision.schemas import (
    ALL_TOOL_DOMAINS,
    VALID_FILE_CATEGORIES,
    DeskScheduleVerdict,
    ForgetConsentVerdict,
    MoodEnergy,
    TurnDecision,
)
from app.llm.text_utils import strip_think_tags

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")
_VALID_DOMAIN_SET = frozenset(ALL_TOOL_DOMAINS)
_VALID_MOODS: frozenset[str] = frozenset({"playful", "neutral", "tired_low", "stressed"})

_DOMAIN_SYNONYMS: dict[str, str] = {
    "accounting": "finance",
    "expense": "finance",
    "money": "finance",
    "transaction": "finance",
    "budget": "finance",
    "calendar": "schedule",
    "todo": "schedule",
    "reminder": "schedule",
    "pomodoro": "schedule",
    "timeline": "schedule",
    "habits": "habit",
    "checkin": "habit",
    "attachments": "attachment",
    "file": "attachment",
    "files": "attachment",
    "image": "attachment",
    "pdf": "attachment",
    "journal": "diary",
    "preference": "profile",
    "preferences": "profile",
    "l1": "profile",
    "notifications": "notification",
    "notify": "notification",
    "memory": "memory_search",
    "recall": "memory_search",
    "search": "web_search",
    "web": "web_search",
    "internet": "web_search",
    "browse": "web_search",
    "goals": "goal",
    "north_star": "goal",
    "annual_goal": "goal",
    "review_goal": "goal",
}


class DecisionParseError(ValueError):
    """Raised when Decision LLM output cannot be parsed into a valid JSON object."""


def _clamp_confidence(raw: Any, default: float = 0.0) -> float:
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return default
    if val > 1.0 and val <= 100.0:
        val = val / 100.0
    return max(0.0, min(1.0, val))


def _coerce_bool(raw: Any, default: bool = False) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return bool(raw)
    if isinstance(raw, str):
        cleaned = raw.strip().lower()
        if cleaned in ("true", "1", "yes", "on"):
            return True
        if cleaned in ("false", "0", "no", "off"):
            return False
    return default


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Strip <think>/markdown fences, tolerate trailing commas, and parse outermost JSON dict."""
    cleaned = strip_think_tags(raw_text or "").strip()
    if not cleaned:
        raise DecisionParseError("Empty decision output.")

    fence_match = _JSON_FENCE_RE.search(cleaned)
    candidate = fence_match.group(1).strip() if fence_match else cleaned
    attempts: list[str] = [candidate, cleaned]
    start, end = candidate.find("{"), candidate.rfind("}")
    if start != -1 and end > start:
        attempts.append(candidate[start : end + 1])

    for raw_cand in attempts:
        for text in (raw_cand, _TRAILING_COMMA_RE.sub(r"\1", raw_cand)):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue
    raise DecisionParseError("Could not extract a valid JSON object from decision output.")


def parse_turn_decision(raw_text: str, *, latency_ms: int = 0) -> TurnDecision:
    """Parse Gate 1 JSON output with synonym mapping, domain whitelisting, and safe clamping."""
    data = extract_json_object(raw_text)
    raw_domains = data.get("tool_domains")
    domains: list[str] = []
    if isinstance(raw_domains, list):
        for item in raw_domains:
            norm = str(item or "").strip().lower()
            mapped = _DOMAIN_SYNONYMS.get(norm, norm)
            if mapped in _VALID_DOMAIN_SET and mapped not in domains:
                domains.append(mapped)

    raw_mood = str(data.get("user_mood_energy") or "neutral").strip().lower()
    mood: MoodEnergy = raw_mood if raw_mood in _VALID_MOODS else "neutral"  # type: ignore[assignment]

    raw_cats = data.get("target_file_categories")
    cats: list[str] = []
    if isinstance(raw_cats, list):
        for item in raw_cats:
            norm = str(item or "").strip().lower()
            if norm in VALID_FILE_CATEGORIES and norm not in cats:
                cats.append(norm)

    tone_hint = str(data.get("tone_hint") or "").strip()[:40]
    return TurnDecision(
        tool_domains=domains,
        needs_memory_recall=_coerce_bool(data.get("needs_memory_recall"), default=True),
        user_mood_energy=mood,
        tone_hint=tone_hint,
        target_file_categories=cats,
        confidence=_clamp_confidence(data.get("confidence"), default=0.0),
        used_fallback=False,
        latency_ms=latency_ms,
    )


def parse_forget_consent(raw_text: str, *, latency_ms: int = 0) -> ForgetConsentVerdict:
    """Parse Gate 2 JSON verdict for safe memory forget confirmation."""
    data = extract_json_object(raw_text)
    return ForgetConsentVerdict(
        is_unambiguous_consent=_coerce_bool(data.get("is_unambiguous_consent"), default=False),
        confidence=_clamp_confidence(data.get("confidence"), default=0.0),
        reason=str(data.get("reason") or "").strip()[:120],
        used_fallback=False,
        latency_ms=latency_ms,
    )


def parse_desk_schedule(raw_text: str, *, latency_ms: int = 0) -> DeskScheduleVerdict:
    """Parse Gate 3 JSON verdict for semantic desk-work schedule classification."""
    data = extract_json_object(raw_text)
    return DeskScheduleVerdict(
        is_desk_work=_coerce_bool(data.get("is_desk_work"), default=False),
        confidence=_clamp_confidence(data.get("confidence"), default=0.0),
        reason=str(data.get("reason") or "").strip()[:120],
        used_fallback=False,
        latency_ms=latency_ms,
    )
