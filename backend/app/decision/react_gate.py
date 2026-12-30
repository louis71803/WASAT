"""Decision gate for Discord react-only lightweight emoji responses (System One / Chat JSON / Whitelist)."""

from __future__ import annotations

import asyncio
import inspect
import logging
import re
import time
from typing import Any, Literal

import aiosqlite
from pydantic import BaseModel, Field

from app.decision.config import get_decision_config, record_trace
from app.decision.parser import DecisionParseError, extract_json_object
from app.decision.systemone_adapter import _extract_noul_prob
from app.llm.base import LLMConfigurationError
from app.llm.decision_client import (
    DecisionClientError,
    call_systemone,
    is_chat_completions_unsupported_error,
)
from app.llm.factory import get_llm_client_for_role, has_role_client_override
from app.llm.roles import resolve_role_endpoint

logger = logging.getLogger("decision.react_gate")

REACT_ONLY_TIMEOUT_SEC = 2.5
REACT_ONLY_MIN_CONFIDENCE = 0.78
SAFE_REACT_EMOJIS: frozenset[str] = frozenset({"👍", "👌", "🌙", "😄", "❤️", "✨"})
_CHOICE_TO_EMOJI: dict[str, str] = {
    "thumbs_up": "👍", "ok_hand": "👌", "moon": "🌙", "smile": "😄", "heart": "❤️", "sparkle": "✨",
}
_EMOJI_CRITERIA: dict[str, str] = {
    "thumbs_up": "👍 贊同/收到", "ok_hand": "👌 好喔/沒問題", "moon": "🌙 晚安/去睡覺",
    "smile": "😄 哈哈/覺得好笑", "heart": "❤️ 感謝/溫暖回應", "sparkle": "✨ 加油/太棒了",
}
_EXACT_WHITELIST: dict[str, str] = {
    "晚安": "🌙", "睡了": "🌙", "去睡了": "🌙", "晚安囉": "🌙",
    "好喔": "👌", "好的": "👌", "好唷": "👌", "收到": "👌", "了解": "👌",
    "知道了": "👌", "ok": "👌", "okok": "👌", "好啦": "👌",
    "謝謝": "❤️", "感謝": "❤️", "謝啦": "❤️", "thanks": "❤️",
    "哈哈": "😄", "哈哈哈": "😄", "笑死": "😄", "xd": "😄",
}
_STRIP_PUNCT_RE = re.compile(r"[\s~!！。，,、.~～…·「」『』（）()]+")


class ReactOnlyVerdict(BaseModel):
    """Structured verdict for whether a short Discord message only needs an emoji reaction."""

    react_only: bool = False
    emoji: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    source: Literal["systemone", "chat_json", "heuristic"] = "heuristic"
    latency_ms: int = 0


def _normalize_choice_emoji(raw_ans: Any) -> str:
    key = raw_ans.strip() if isinstance(raw_ans, str) else ""
    if not key and isinstance(raw_ans, dict):
        key = next((str(raw_ans[f]).strip() for f in ("choice", "answer", "selected", "label") if isinstance(raw_ans.get(f), str) and str(raw_ans[f]).strip()), "")
        if not key:
            dist = raw_ans.get("distribution") or raw_ans.get("probabilities") or raw_ans.get("scores")
            if isinstance(dist, dict) and dist:
                key = str(max(((k, float(v)) for k, v in dist.items() if isinstance(v, (int, float))), key=lambda kv: kv[1], default=("", 0.0))[0]).strip()
    return _CHOICE_TO_EMOJI.get(key, key if key in SAFE_REACT_EMOJIS else "👌")


def _heuristic_react_only(user_text: str) -> ReactOnlyVerdict:
    emoji = _EXACT_WHITELIST.get(_STRIP_PUNCT_RE.sub("", user_text or "").lower(), "")
    return ReactOnlyVerdict(react_only=bool(emoji), emoji=emoji, confidence=0.9 if emoji else 0.0, source="heuristic", latency_ms=0)


async def _run_systemone_react(db: aiosqlite.Connection, state_text: str) -> ReactOnlyVerdict | None:
    started = time.perf_counter()
    try:
        ep = await resolve_role_endpoint(db, "decision")
        questions = {
            "should_react_only": {
                "type": "noul",
                "instructions": "判斷這句話是否僅為純道別、純附和或句點收尾（如晚安／好喔／收到／謝謝／哈哈），只需按一個 Emoji 回應即可、不需要文字回覆或工具操作。",
                "criteria": {"true": "純短句道別、附和、致謝或笑聲收尾，無提問且無待辦或工具需求", "false": "包含新話題、疑問、情緒傾訴、請求協助或任何可能需文字回覆的內容"},
            },
            "reaction_emoji": {"type": "choice", "instructions": "為這句簡短附和或道別選出 1 顆最貼切的 Emoji。", "criteria": _EMOJI_CRITERIA},
        }
        answers = await asyncio.wait_for(
            call_systemone(base_url=ep.base_url, api_key=ep.api_key, model=ep.model,
                           state=state_text, questions=questions, timeout=REACT_ONLY_TIMEOUT_SEC),
            timeout=REACT_ONLY_TIMEOUT_SEC,
        )
        ms = int((time.perf_counter() - started) * 1000)
        prob = _extract_noul_prob(answers.get("should_react_only"))
        if prob is None or prob < REACT_ONLY_MIN_CONFIDENCE:
            return ReactOnlyVerdict(react_only=False, emoji="", confidence=prob or 0.0, source="systemone", latency_ms=ms)
        return ReactOnlyVerdict(react_only=True, emoji=_normalize_choice_emoji(answers.get("reaction_emoji")), confidence=prob, source="systemone", latency_ms=ms)
    except (TimeoutError, DecisionClientError, Exception) as exc:  # noqa: BLE001 — Fail-Open
        logger.debug("System One react_only failed, fallback: %s", exc)
        return None


async def _run_chat_json_react(db: aiosqlite.Connection, state_text: str) -> tuple[ReactOnlyVerdict | None, bool]:
    started = time.perf_counter()
    msgs = [
        {"role": "system", "content": '判斷短句是否僅需按一顆 Emoji（純道別/純附和/謝謝/哈哈，不需文字回覆或工具）。只回 JSON：{"react_only": bool, "emoji": "👍|👌|🌙|😄|❤️|✨", "confidence": 0.0-1.0}'},
        {"role": "user", "content": state_text},
    ]
    try:
        client = await get_llm_client_for_role(db, "decision")
        kwargs: dict[str, Any] = {"messages": msgs, "tools": None, "temperature": 0.0}
        params = inspect.signature(client.chat).parameters
        if "max_tokens" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            kwargs["max_tokens"] = 96
        resp = await asyncio.wait_for(client.chat(**kwargs), timeout=REACT_ONLY_TIMEOUT_SEC)
        ms = int((time.perf_counter() - started) * 1000)
        parsed = extract_json_object((resp.content or "").strip())
        conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.0) or 0.0)))
        emoji = str(parsed.get("emoji") or "").strip()
        ok = bool(parsed.get("react_only")) and conf >= REACT_ONLY_MIN_CONFIDENCE and emoji in SAFE_REACT_EMOJIS
        return ReactOnlyVerdict(react_only=ok, emoji=emoji if ok else "", confidence=conf, source="chat_json", latency_ms=ms), False
    except (TimeoutError, LLMConfigurationError, DecisionParseError, ValueError, Exception) as exc:  # noqa: BLE001
        logger.debug("Chat JSON react_only failed, fallback: %s", exc)
        return None, is_chat_completions_unsupported_error(exc)


async def decide_react_only(db: aiosqlite.Connection, *, user_text: str, recent_context: str = "") -> ReactOnlyVerdict:
    """Decide whether a short Discord message should receive only an emoji reaction (Fail-Open)."""
    cfg = await get_decision_config(db)
    state_text = "\n\n".join(p for p in (
        f"近期對話：\n{recent_context.strip()[:260]}" if recent_context.strip() else "",
        f"使用者本輪訊息：{(user_text or '').strip()[:120]}",
    ) if p)

    verdict: ReactOnlyVerdict | None = None
    if cfg.role_configured:
        use_mock_chat = has_role_client_override("decision")
        if not use_mock_chat and cfg.effective_protocol == "systemone":
            verdict = await _run_systemone_react(db, state_text)
        else:
            verdict, unsupported = await _run_chat_json_react(db, state_text)
            if verdict is None and unsupported and not use_mock_chat and cfg.api_protocol == "auto":
                verdict = await _run_systemone_react(db, state_text)

    if verdict is None:
        verdict = _heuristic_react_only(user_text)
        record_trace("discord_react_only", 0, f"[heuristic] react={verdict.react_only} emoji={verdict.emoji or '-'}", fallback=True)
        return verdict

    record_trace("discord_react_only", verdict.latency_ms,
                 f"[{verdict.source}] react={verdict.react_only} emoji={verdict.emoji or '-'} conf={verdict.confidence:.2f}", fallback=False)
    return verdict


__all__ = ["REACT_ONLY_MIN_CONFIDENCE", "SAFE_REACT_EMOJIS", "ReactOnlyVerdict", "decide_react_only"]
