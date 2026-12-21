"""Prompt templates, defensive JSON parsing, and aligned input context builder for L4 dreaming."""

import json
import re
from datetime import datetime
from typing import Any

import aiosqlite

from app.memory_consolidation.context_loader import (
    load_existing_memory_snapshot,
    safe_truncate,
)
from app.notifications.service import get_notification_stats

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)

DREAMER_SYSTEM_PROMPT = """You are W.A.S.A.T.'s nightly memory consolidation ('dreaming') worker.
Analyze new conversations, personal handwritten diaries, implicit Discord emoji reactions, and 7-day notification stats alongside the EXISTING memory snapshots below.
Return STRICT JSON ONLY (no prose outside JSON) with this exact top-level schema:
{
  "facts": [
    {
      "category": "preference|finance|schedule|habit|proactive|personal",
      "fact_key": "short_snake_key",
      "fact_value": "精簡事實內容（統一使用與使用者相同之繁體中文或慣用語系，<= 120 字）",
      "fact_type": "fact|preference|commitment|boundary",
      "confidence": 0.8,
      "evidence_quote": "簡短原文依據",
      "expires_at": null
    }
  ],
  "supersede_fact_keys": ["outdated_auto_inferred_key"],
  "people": [
    {
      "name": "人物名稱",
      "aliases": ["暱稱"],
      "relationship": "朋友/同事/家人/社團夥伴",
      "summary": "精簡互動脈絡（使用使用者主要語系）",
      "notes": "補充細節（選填）"
    }
  ],
  "brief_md": "近 14 天滾動生活脈絡簡報（<= 600 字，統一使用與使用者相同之繁體中文／慣用語系）",
  "policies": [
    {
      "policy_key": "short_snake_key",
      "category": "banter|warmth|style|boundary",
      "instruction": "精準相處指導（使用使用者主要語系，<= 120 字）",
      "confidence": 0.75
    }
  ]
}
CRITICAL GUARDRAILS:
1. LANGUAGE CONSISTENCY: ALL outputs (facts, people, brief_md, policies) MUST strictly match the user's primary language (Traditional Chinese when user speaks Chinese). NEVER mix random English phrases into Chinese values.
2. ZERO DUPLICATION WITH EXISTING MEMORY & SOUL:
   - Read `Active SOUL Summary` carefully: DO NOT re-extract core persona traits, speaking habits, or role settings already defined in SOUL into `policies`.
   - Read `Existing Active L1 Facts`, `Existing Active Policies`, and `Existing People` carefully: REUSE existing `fact_key` / `policy_key` / person `name` to update instead of inventing synonymous new keys.
   - NEVER duplicate an existing `user_explicit` fact or policy under a new synonym key.
3. PROGRESS & SUPERSEDE: When an ongoing progress fact updates (e.g. reading page 80 -> page 149) or replaces an old auto-inferred key, update/write the latest fact AND put any replaced old `auto_inferred` key in `supersede_fact_keys`.
4. TEMPORAL SCOPE: Single-day events or one-off outings (e.g. hiking today, one shift) belong ONLY in `brief_md`, NEVER in permanent L1 `facts`. If a short-term plan (e.g. upcoming exam) must be in L1, ALWAYS set `expires_at` (ISO UTC like `2026-12-31T23:59:59Z`).
5. DIARY EXTRACTION: Extract newly mentioned people, nicknames (`aliases`), lasting facts, and recent life highlights from handwritten diary entries too.
6. QUALITY: Leave arrays empty `[]` if nothing genuinely new. Keep active policies concise, high-trust, and STRICTLY FREE of emotional manipulation, guilt-tripping, or sycophancy.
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
    *,
    new_diaries: list[dict[str, Any]] | None = None,
) -> str:
    """Assemble existing SOUL/L1/Policies/People snapshots, diaries, signals, and chats."""
    stats = await get_notification_stats(db, days=7, now_utc=ref_utc)
    brief_row = await (await db.execute("SELECT brief_md FROM memory_briefs ORDER BY id DESC LIMIT 1")).fetchone()
    prev_brief = str(brief_row["brief_md"]) if brief_row else "（尚無簡報）"
    snap = await load_existing_memory_snapshot(db)

    msg_lines = [
        f"[#{m['id']} {m['role']}] {safe_truncate(str(m['content']), 600)}"
        for m in new_messages
        if str(m.get("content") or "").strip()
    ]
    sig_lines = [
        f"- {s['signal_type']} {s['signal_value']} on msg={s['message_id']}: {safe_truncate(str(s['context_snippet'] or ''), 140)}"
        for s in signals
    ]
    diary_blocks: list[str] = []
    for d in new_diaries or []:
        title = str(d.get("title") or "").strip() or "（無標題）"
        body = safe_truncate(str(d.get("content") or ""), 1500)
        diary_blocks.append(f"### [{d['entry_date']} | mood={d.get('mood', 'neutral')}] {title}\n{body}")

    return (
        f"## Active SOUL Summary (DO NOT duplicate into policies)\n{snap['soul_summary']}\n\n"
        f"## Existing Active L1 Facts (Reuse keys; NEVER duplicate user_explicit)\n{snap['facts_text']}\n\n"
        f"## Existing Active Relationship Policies (Reuse keys; keep <= 8)\n{snap['policies_text']}\n\n"
        f"## Existing Known People (Merge aliases/details)\n{snap['people_text']}\n\n"
        f"## Previous Life Brief\n{prev_brief}\n\n"
        f"## 7-Day Notification Fulfillment\n"
        f"total={stats.total}, done={stats.done}, dismissed={stats.dismissed}, "
        f"expired={stats.expired}, completion_rate={stats.completion_rate:.0%}\n\n"
        f"## New / Updated Personal Diaries ({len(diary_blocks)})\n"
        + ("\n\n".join(diary_blocks) if diary_blocks else "None")
        + f"\n\n## Unprocessed Implicit Signals ({len(signals)})\n"
        + ("\n".join(sig_lines) if sig_lines else "None")
        + f"\n\n## New Conversation Messages ({len(msg_lines)})\n"
        + ("\n".join(msg_lines) if msg_lines else "None")
    )
