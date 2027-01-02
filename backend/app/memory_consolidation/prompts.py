"""Prompt templates and defensive JSON parsing for dual-track (Layer A + Layer B) L4 dreaming."""

import json
import re
from datetime import datetime
from typing import Any

import aiosqlite

from app.memory_consolidation.context_loader import (
    load_existing_memory_snapshot,
    safe_truncate,
)
from app.notifications.schemas import NotificationStatsResponse
from app.notifications.service import get_notification_stats

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)

DREAMER_SYSTEM_PROMPT = """You are W.A.S.A.T.'s Layer-A objective nightly memory consolidation worker.
Analyze new conversations (which may involve multiple distinct companion personas), handwritten diaries, and 7-day notification stats alongside EXISTING shared memory snapshots.
Return STRICT JSON ONLY (no prose outside JSON) with this exact top-level schema:
{
  "facts": [
    {
      "category": "preference|finance|schedule|habit|proactive|personal",
      "fact_key": "short_snake_key",
      "fact_value": "客觀中性事實內容（統一使用使用者主要語系，<= 120 字）",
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
      "summary": "客觀精簡互動脈絡（使用使用者主要語系）",
      "notes": "補充細節（選填）"
    }
  ],
  "brief_md": "近 14 天滾動客觀生活脈絡簡報（<= 600 字，統一使用使用者主要語系）",
  "new_open_loops": [
    {
      "title": "值得事後關心的真實生活懸案或短期實務待續短標題（<= 60 字）",
      "context_note": "1 句背景脈絡（<= 180 字）",
      "category": "work_study|health|relationship|decision|life",
      "follow_up_after_hours": 24,
      "expires_in_days": 14
    }
  ],
  "resolve_open_loop_ids": [],
  "interest_signals": [
    {
      "topic": "2..8 字純公開大類興趣詞（如 郊山步道、本地LLM、手沖咖啡、獨立遊戲）",
      "source_hint": "1 句本機情境脈絡（<= 80 字，僅供本機語境串聯）",
      "is_event": false
    }
  ]
}
CRITICAL GUARDRAILS:
1. STRICT PERSONA NEUTRALITY: Messages may show different companion names like `assistant(惠惠)`. Extract ONLY objective real-world facts about the USER, real people, and neutral third-person `brief_md`. NEVER copy any companion's catchphrases, self-pronouns (e.g. 吾輩), or roleplay backstory into facts or brief_md. STRICTLY FORBIDDEN in Layer-A `facts`: any single-persona roleplay gags, universe banter, piggyback/teasing jokes, or character-specific addressing/affection preferences (e.g. `*_roleplay`, `megumin_*`, `castor_*`, `pollux_*`) — omit those completely in Layer A so Layer B handles them per `persona_id`.
2. LANGUAGE CONSISTENCY: ALL outputs MUST match the user's primary language (Traditional Chinese when user speaks Chinese).
3. ZERO DUPLICATION: Reuse existing `fact_key` / person `name`; NEVER duplicate an existing `user_explicit` fact under a synonym key.
4. PROGRESS & SUPERSEDE: Update ongoing progress facts and put replaced old `auto_inferred` keys in `supersede_fact_keys`.
5. TEMPORAL SCOPE: One-off single-day events belong ONLY in `brief_md`, NEVER in permanent L1 `facts`. Short-term plans in L1 MUST set `expires_at` (ISO UTC).
6. DIARY EXTRACTION: Extract newly mentioned people, aliases, lasting facts, and life highlights from handwritten diaries.
7. QUALITY: Leave arrays empty `[]` if nothing genuinely new. Do NOT output relationship policies in Layer A.
8. WEEKLY LIFE RHYTHM: If "Past 7-Day Life Rhythm Summary (For L3 Brief Only)" is present, weave it ONLY as a brief natural life-rhythm trend into `brief_md` (e.g., "上週專注節奏很好、餐飲開銷稍高"). STRICTLY FORBIDDEN to write weekly aggregate statistics or numbers into permanent L1 `facts`!
9. OPEN LOOPS: Add meaningful unresolved real-life matters (e.g., upcoming interview, exam, doctor visit, major pending decision, feeling unwell -> default `expires_in_days`: 7..14) OR short-lived practical unfinished follow-ups explicitly left pending (e.g., 「合庫還沒對帳」「明天要補寄文件」「影印論文待取件」 -> set `expires_in_days`: 3..5). NEVER add trivial one-off errands (like eating ramen or buying coffee). If an existing active Open-Loop has already concluded in the messages, include its integer id in `resolve_open_loop_ids`.
10. INTEREST SIGNALS: Extract 0..2 purely public interest topics (2..8 chars) suitable for finding fresh public content online (tech, astronomy, anime, games, hiking, coffee, photography, cooking, movies, sports). STRICTLY FORBIDDEN: any real person names, school names, flight codes, bills/finance, or chores (繳費, 寄信, 倒垃圾). Set `is_event=true` only for a freshly completed personal experience (e.g. just went hiking / visited an exhibition). Leave `[]` if none.
"""

POLICY_DREAMER_SYSTEM_PROMPT = """You are W.A.S.A.T.'s Layer-B per-persona relationship policy reviewer.
Review ONLY this single companion persona's SOUL, its existing relationship policies, its own recent conversations, and its own implicit interaction signals.
Return STRICT JSON ONLY (no prose outside JSON):
{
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
1. DO NOT duplicate base persona traits, catchphrases, or role settings already defined in THIS persona's SOUL into `policies`.
2. Character-specific interaction dynamics, banter styles, or recurring jokes that apply ONLY to this persona (not already hardcoded in SOUL) belong in this persona's `policies` (`category="banter"` or `"style"`), NEVER in global L1 facts.
3. Reuse existing `policy_key` to refine policies; NEVER duplicate an existing `user_explicit` policy under a new synonym key.
4. Keep active policies concise, high-trust, matching user's language, and STRICTLY FREE of emotional manipulation, guilt-tripping, or sycophancy.
5. Return `{"policies": []}` if no new interaction insight is needed for this persona.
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


def _format_layer_a_message(m: dict[str, Any]) -> str:
    role = str(m.get("role") or "user")
    p_name = str(m.get("persona_name") or "").strip()
    if p_name:
        speaker = f"user -> {p_name}" if role == "user" else f"assistant({p_name})"
    else:
        speaker = role
    return f"[#{m['id']} {speaker}] {safe_truncate(str(m['content']), 600)}"


async def build_dream_input_prompt(
    db: aiosqlite.Connection,
    new_messages: list[dict[str, Any]],
    signals: list[dict[str, Any]],
    ref_utc: datetime,
    *,
    new_diaries: list[dict[str, Any]] | None = None,
    weekly_life_summary: str = "",
) -> str:
    """Assemble persona-neutral Layer-A prompt (facts/people/brief/diaries/chats, zero SOUL)."""
    stats = await get_notification_stats(db, days=7, now_utc=ref_utc)
    brief_row = await (await db.execute("SELECT brief_md FROM memory_briefs ORDER BY id DESC LIMIT 1")).fetchone()
    prev_brief = str(brief_row["brief_md"]) if brief_row else "（尚無簡報）"
    snap = await load_existing_memory_snapshot(db)

    msg_lines = [
        _format_layer_a_message(m) for m in new_messages if str(m.get("content") or "").strip()
    ]
    diary_blocks: list[str] = []
    for d in new_diaries or []:
        title = str(d.get("title") or "").strip() or "（無標題）"
        body = safe_truncate(str(d.get("content") or ""), 1500)
        diary_blocks.append(f"### [{d['entry_date']} | mood={d.get('mood', 'neutral')}] {title}\n{body}")

    weekly_block = (
        f"## Past 7-Day Life Rhythm Summary (For L3 Brief Only)\n{weekly_life_summary.strip()}\n\n"
        if weekly_life_summary.strip()
        else ""
    )

    return (
        "## Active SOUL Summary (Intentionally Omitted for Persona-Neutral Layer A)\nNone\n\n"
        f"## Existing Active L1 Facts (Reuse keys; NEVER duplicate user_explicit)\n{snap['facts_text']}\n\n"
        f"## Existing Known People (Merge aliases/details)\n{snap['people_text']}\n\n"
        f"## Existing Active Open-Loops (Resolve IDs if concluded; avoid duplicates)\n{snap.get('open_loops_text', 'None')}\n\n"
        f"## Existing Active Interest Seeds (Reuse topic names when relevant)\n{snap.get('interest_seeds_text', 'None')}\n\n"
        f"## Previous Life Brief\n{prev_brief}\n\n"
        f"## 7-Day Notification Fulfillment\n"
        f"total={stats.total}, done={stats.done}, dismissed={stats.dismissed}, "
        f"expired={stats.expired}, completion_rate={stats.completion_rate:.0%}\n\n"
        f"{weekly_block}"
        f"## New / Updated Personal Diaries ({len(diary_blocks)})\n"
        + ("\n\n".join(diary_blocks) if diary_blocks else "None")
        + f"\n\n## New Conversation Messages ({len(msg_lines)})\n"
        + ("\n".join(msg_lines) if msg_lines else "None")
    )


def build_policy_dream_input_prompt(
    *,
    persona_name: str,
    soul_summary: str,
    existing_policies_text: str,
    persona_messages: list[dict[str, Any]],
    persona_signals: list[dict[str, Any]],
    stats: NotificationStatsResponse,
) -> str:
    """Assemble focused Layer-B prompt isolated to a single persona's SOUL, chats, and signals."""
    msg_lines = [
        f"[#{m['id']} {m['role']}] {safe_truncate(str(m['content']), 500)}"
        for m in persona_messages
        if str(m.get("content") or "").strip()
    ]
    sig_lines = [
        f"- {s['signal_type']} {s['signal_value']} on msg={s['message_id']}: "
        f"{safe_truncate(str(s['context_snippet'] or ''), 140)}"
        for s in persona_signals
    ]
    return (
        f"## Target Persona: {persona_name}\n"
        f"## Persona SOUL Summary (DO NOT duplicate into policies)\n{soul_summary}\n\n"
        f"## Existing Active Relationship Policies for {persona_name} (Reuse keys; keep <= 8)\n"
        f"{existing_policies_text}\n\n"
        f"## 7-Day Notification Fulfillment\n"
        f"total={stats.total}, done={stats.done}, dismissed={stats.dismissed}, "
        f"expired={stats.expired}, completion_rate={stats.completion_rate:.0%}\n\n"
        f"## Implicit Signals for {persona_name} ({len(sig_lines)})\n"
        + ("\n".join(sig_lines) if sig_lines else "None")
        + f"\n\n## Recent Conversation Messages with {persona_name} ({len(msg_lines)})\n"
        + ("\n".join(msg_lines) if msg_lines else "None")
    )
