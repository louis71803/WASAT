"""Ultra-compact JSON-only prompt builders for M14B Decision Gates 1, 2, and 3."""

from typing import Any

_GATE1_SYSTEM = (
    "You are W.A.S.A.T.'s fast JSON routing gate. Reply with ONE strict JSON object only, no prose.\n"
    "Valid tool_domains: finance, schedule, habit, goal, attachment, forget, diary, profile, notification, memory_search, web_search.\n"
    "- goal: reviewing, tracking, creating, or adjusting annual North Star goals, milestones, child actions, or checking annual slow-think reflections.\n"
    "- schedule: calendar events, todos, reminders, pomodoro, OR when the user reports they completed/sent/emailed/handled something (已完成/已寄出/已發給/已處理) that may match a pending todo to check off.\n"
    "- web_search: live news, latest discussions, weather/movie/restaurant/travel recs, latest docs, fact-checks, or reading a user-pasted URL.\n"
    "- Multi-select allowed for compound turns (e.g. workout + protein expense -> [\"habit\",\"schedule\",\"finance\"]).\n"
    "- Pure casual chat / emotional venting / general Q&A -> tool_domains: [].\n"
    "- needs_memory_recall: true ONLY if recalling past conversations/diaries/people/history helps; false for simple commands or small talk.\n"
    "- user_mood_energy: playful | neutral | tired_low | stressed.\n"
    "- tone_hint: <=15 Traditional Chinese chars tone tip when tired_low/stressed/playful, else \"\".\n"
    "- target_file_categories: subset of [receipt_invoice, schedule_poster, document_study, screenshot_ui, personal_photo, meme_sticker, other] when looking up attachments, else [].\n"
    "Output JSON schema: "
    "{\"tool_domains\":[],\"needs_memory_recall\":false,\"user_mood_energy\":\"neutral\","
    "\"tone_hint\":\"\",\"target_file_categories\":[],\"confidence\":0.9}"
)

_GATE2_SYSTEM = (
    "You are an objective safety gate for IRREVERSIBLE memory deletion.\n"
    "Judge ONLY whether the user's latest reply is an EXPLICIT, UNAMBIGUOUS, FULL consent to execute the pending forget plan.\n"
    "Silence, hesitation, sarcasm, questions, partial agreement (e.g. '再想想', '先刪一半', '好像可以吧') MUST return false.\n"
    "Reply with ONE strict JSON object only: "
    "{\"is_unambiguous_consent\":false,\"confidence\":0.95,\"reason\":\"short reason\"}"
)

_GATE3_SYSTEM = (
    "You classify whether an active calendar event means the user is likely sitting at a computer desk "
    "where gentle hydration/eye-break reminders are appropriate.\n"
    "- true: writing thesis/paper, reading papers, preparing slides, coding, online self-study, desk work.\n"
    "- false: dining, sports, commuting, doctor, shopping, club activity, lab fieldwork, outdoor errands, in-person meeting away from desk.\n"
    "Reply with ONE strict JSON object only: "
    "{\"is_desk_work\":false,\"confidence\":0.85,\"reason\":\"short reason\"}"
)


def build_turn_routing_messages(
    user_text: str,
    recent_summary: str = "",
    active_locks_hint: str = "",
) -> list[dict[str, Any]]:
    """Build compact messages for Gate 1 turn routing, auto-recall, and mood reading."""
    parts: list[str] = []
    if recent_summary.strip():
        parts.append(f"[Recent]\n{recent_summary.strip()[:500]}")
    if active_locks_hint.strip():
        parts.append(f"[ActiveState]\n{active_locks_hint.strip()[:240]}")
    parts.append(f"[CurrentUser]\n{(user_text or '').strip()[:600]}")
    return [
        {"role": "system", "content": _GATE1_SYSTEM},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def build_forget_consent_messages(
    user_message: str,
    scope_summary: str,
) -> list[dict[str, Any]]:
    """Build sanitized messages for Gate 2 safe-forget consent check (zero sensitive plaintext)."""
    body = (
        f"[PendingForgetScope]\n{(scope_summary or '').strip()[:200]}\n\n"
        f"[UserLatestReply]\n{(user_message or '').strip()[:400]}"
    )
    return [
        {"role": "system", "content": _GATE2_SYSTEM},
        {"role": "user", "content": body},
    ]


def build_desk_schedule_messages(
    title: str,
    description: str = "",
) -> list[dict[str, Any]]:
    """Build compact messages for Gate 3 unknown active schedule desk-work classification."""
    body = f"Title: {(title or '').strip()[:120]}"
    if description.strip():
        body += f"\nDescription: {description.strip()[:200]}"
    return [
        {"role": "system", "content": _GATE3_SYSTEM},
        {"role": "user", "content": body},
    ]
