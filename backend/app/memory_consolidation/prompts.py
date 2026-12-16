"""Prompt templates, defensive JSON parsing, and input context builder for L4 dreaming."""

import json
import re
from datetime import datetime
from typing import Any

import aiosqlite

from app.notifications.service import get_notification_stats

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)

DREAMER_SYSTEM_PROMPT = """You are W.A.S.A.T.'s nightly memory consolidation ('dreaming') worker.
Analyze the new conversations, implicit Discord emoji reactions, and 7-day notification fulfillment stats.
Return STRICT JSON ONLY (no prose outside JSON) with this exact top-level schema:
{
  "facts": [
    {"category": "preference|finance|schedule|habit|proactive|personal", "fact_key": "short_snake_key", "fact_value": "concise fact", "fact_type": "fact|preference|commitment|boundary", "confidence": 0.8, "evidence_quote": "short quote"}
  ],
  "people": [
    {"name": "Person Name", "aliases": ["nickname"], "relationship": "friend/colleague/family", "summary": "concise context", "notes": "optional detail"}
  ],
  "brief_md": "Rolling 14-day life context summary (<= 600 chars, Traditional Chinese / matching user language).",
  "policies": [
    {"policy_key": "short_key", "category": "banter|warmth|style|boundary", "instruction": "clear companion behavior guideline", "confidence": 0.75}
  ]
}
CRITICAL GUARDRAILS:
- Only extract high-signal, grounded facts/people; leave arrays empty [] if nothing new.
- Keep brief_md concise (<= 600 characters).
- Keep relationship policies <= 8 active guidelines focused on HIGH TRUST, natural playful humor/banter when appropriate, and gentle support when tired.
- STRICTLY FORBIDDEN: emotional manipulation, guilt-tripping, or sycophancy.
"""


def parse_dream_json(raw_text: str) -> dict[str, Any] | None:
    """Defensively parse Worker LLM JSON output, tolerating fenced code blocks."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return None
    fence_match = _JSON_FENCE_RE.search(cleaned)
    candidate = fence_match.group(1).strip() if fence_match else cleaned
    for text in (candidate, cleaned):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(candidate[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
    return None


async def build_dream_input_prompt(
    db: aiosqlite.Connection,
    new_messages: list[dict[str, Any]],
    signals: list[dict[str, Any]],
    ref_utc: datetime,
) -> str:
    """Assemble previous life brief, 7-day notification stats, signals, and new chats for Worker LLM."""
    stats = await get_notification_stats(db, days=7, now_utc=ref_utc)
    brief_row = await (await db.execute("SELECT brief_md FROM memory_briefs ORDER BY id DESC LIMIT 1")).fetchone()
    prev_brief = str(brief_row["brief_md"]) if brief_row else "（尚無簡報）"

    msg_lines = [f"[#{m['id']} {m['role']}] {str(m['content']).strip()[:260]}" for m in new_messages]
    sig_lines = [
        f"- {s['signal_type']} {s['signal_value']} on msg={s['message_id']}: {s['context_snippet']}"
        for s in signals
    ]
    return (
        f"## Previous Life Brief\n{prev_brief}\n\n"
        f"## 7-Day Notification Fulfillment\n"
        f"total={stats.total}, done={stats.done}, dismissed={stats.dismissed}, "
        f"expired={stats.expired}, completion_rate={stats.completion_rate:.0%}\n\n"
        f"## Unprocessed Implicit Signals ({len(signals)})\n"
        + ("\n".join(sig_lines) if sig_lines else "None")
        + f"\n\n## New Conversation Messages ({len(new_messages)})\n"
        + ("\n".join(msg_lines) if msg_lines else "None")
    )
