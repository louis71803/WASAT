"""Decision Gate 4: three-track Avatar Expression & Motion Director (System One / Chat JSON / Heuristic)."""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from typing import Any

import aiosqlite

from app.decision.avatar_capabilities import get_avatar_capabilities
from app.decision.avatar_heuristics import heuristic_avatar_cue, sanitize_avatar_cue
from app.decision.avatar_schemas import AvatarCapabilitiesPayload, AvatarCue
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

logger = logging.getLogger("decision.avatar_director")

GATE4_TIMEOUT_SEC = 2.5
FX_NOUL_THRESHOLD = 0.72
_MAX_CHOICE_OPTIONS = 60
_PARTICLE_CRITERIA: dict[str, str] = {
    "none": "無需外圍漂浮特效粒子（大多數普通對話）",
    "sparkle": "完成任務、成功記帳/打卡、表揚慶祝或閃亮開心時刻",
    "heart": "害羞心動、溫暖感謝或非常親暱的互動",
    "music": "輕鬆愉快、護眼休息放鬆或哼歌好心情",
    "zzz": "犯睏想睡、深夜晚安或疲憊打哈欠",
}


def _extract_choice(raw_ans: Any) -> tuple[str | None, float]:
    if isinstance(raw_ans, str):
        return raw_ans.strip() or None, 0.85
    if isinstance(raw_ans, dict):
        for key in ("choice", "answer", "selected", "label"):
            val = raw_ans.get(key)
            if isinstance(val, str) and val.strip():
                prob = raw_ans.get("probability") or raw_ans.get("confidence") or raw_ans.get("score") or 0.85
                try:
                    return val.strip(), max(0.0, min(1.0, float(prob)))
                except (TypeError, ValueError):
                    return val.strip(), 0.85
        dist = raw_ans.get("distribution") or raw_ans.get("probabilities") or raw_ans.get("scores")
        if isinstance(dist, dict) and dist:
            best_k, best_v = max(
                ((str(k), float(v)) for k, v in dist.items() if isinstance(v, (int, float))),
                key=lambda kv: kv[1],
                default=("", 0.0),
            )
            if best_k:
                return best_k.strip(), max(0.0, min(1.0, best_v))
    return None, 0.0


async def _run_systemone_avatar(
    db: aiosqlite.Connection, caps: AvatarCapabilitiesPayload, state_text: str,
) -> AvatarCue:
    started = time.perf_counter()
    ep = await resolve_role_endpoint(db, "decision")
    expr_criteria: dict[str, str] = {"neutral": "平靜自然、無明顯強烈情緒"}
    for item in caps.expressions[:_MAX_CHOICE_OPTIONS]:
        expr_criteria[item.id] = f"{item.label}：{item.cue}" if item.label else item.cue
    motion_criteria: dict[str, str] = {"none": "無需特別身體動作"}
    for item in caps.motions[:_MAX_CHOICE_OPTIONS]:
        motion_criteria[item.id] = f"{item.label}：{item.cue}" if item.label else item.cue

    questions: dict[str, Any] = {
        "expression": {"type": "choice", "instructions": "選出最符合夥伴這段回覆語氣與情緒的 2.5D 表情。", "criteria": expr_criteria},
        "motion": {"type": "choice", "instructions": "選出最自然的單次動作搭配這段回覆。", "criteria": motion_criteria},
        "outer_particle": {"type": "choice", "instructions": "選出最合適的外圍飄浮氛圍粒子（大多數普通對話選 none）。", "criteria": _PARTICLE_CRITERIA},
    }
    for fx_item in caps.fx_params[:5]:
        questions[f"fx_{fx_item.id}"] = {
            "type": "noul",
            "instructions": f"這段回覆是否強烈需要漫畫特效「{fx_item.label or fx_item.id}」？",
            "criteria": {"true": fx_item.cue or fx_item.id, "false": "語氣溫和或不需要誇張漫畫特效"},
        }

    answers = await call_systemone(
        base_url=ep.base_url, api_key=ep.api_key, model=ep.model,
        state=state_text, questions=questions, timeout=GATE4_TIMEOUT_SEC,
    )
    ms = int((time.perf_counter() - started) * 1000)
    raw_expr, expr_p = _extract_choice(answers.get("expression"))
    raw_motion, motion_p = _extract_choice(answers.get("motion"))
    raw_particle, _ = _extract_choice(answers.get("outer_particle"))

    fx_out: dict[str, float] = {}
    for fx_item in caps.fx_params[:5]:
        prob = _extract_noul_prob(answers.get(f"fx_{fx_item.id}"))
        if prob is not None and prob >= FX_NOUL_THRESHOLD:
            fx_out[fx_item.id] = round(min(1.0, max(0.85, prob)), 2)

    return sanitize_avatar_cue(
        caps,
        expression=None if (raw_expr or "").lower() == "neutral" else raw_expr,
        motion=None if (raw_motion or "").lower() == "none" else raw_motion,
        fx=fx_out, outer_particle=raw_particle or "none",
        hold_ms=4500, confidence=max(expr_p, motion_p), source="systemone", latency_ms=ms,
    )


async def _run_chat_json_avatar(
    db: aiosqlite.Connection, caps: AvatarCapabilitiesPayload, state_text: str,
) -> tuple[AvatarCue | None, int, bool]:
    started = time.perf_counter()
    expr_lines = ", ".join(f"{e.id}({e.cue[:24]})" for e in caps.expressions[:_MAX_CHOICE_OPTIONS])
    motion_lines = ", ".join(f"{m.id}({m.cue[:18]})" for m in caps.motions[:_MAX_CHOICE_OPTIONS])
    fx_lines = ", ".join(f"{f.id}({f.label})" for f in caps.fx_params[:8]) or "none"
    sys_msg = (
        "你是 2.5D 虛擬夥伴的表情導演。只回傳嚴格 JSON，禁止其他文字。\n"
        f"可用 expression (或 null): {expr_lines}\n"
        f"可用 motion (或 null): {motion_lines}\n"
        f"可用 fx (0~1, 僅強烈情緒才加): {fx_lines}\n"
        "可用 outer_particle: none, sparkle, heart, music, zzz\n"
        '格式: {"expression":null,"motion":null,"loop":"Idle","fx":{},"outer_particle":"none","hold_ms":4500,"confidence":0.85}'
    )
    try:
        client = await get_llm_client_for_role(db, "decision")
        kwargs: dict[str, Any] = {
            "messages": [{"role": "system", "content": sys_msg}, {"role": "user", "content": state_text}],
            "tools": None, "temperature": 0.1,
        }
        params = inspect.signature(client.chat).parameters
        if "max_tokens" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            kwargs["max_tokens"] = 200
        resp = await asyncio.wait_for(client.chat(**kwargs), timeout=GATE4_TIMEOUT_SEC)
        ms = int((time.perf_counter() - started) * 1000)
        data = extract_json_object((resp.content or "").strip())
        cue = sanitize_avatar_cue(
            caps, expression=data.get("expression"), motion=data.get("motion"),
            loop=data.get("loop"), fx=data.get("fx"),
            outer_particle=str(data.get("outer_particle") or "none"),
            hold_ms=data.get("hold_ms", 4500), confidence=data.get("confidence", 0.8),
            source="chat_json", latency_ms=ms,
        )
        return cue, ms, False
    except (TimeoutError, LLMConfigurationError, DecisionParseError, Exception) as exc:  # noqa: BLE001 — Fail-Open
        ms = int((time.perf_counter() - started) * 1000)
        logger.warning("Gate 4 chat_json failed (%dms), Fail-Open: %s", ms, exc)
        return None, ms, is_chat_completions_unsupported_error(exc)


async def decide_avatar_cue(
    db: aiosqlite.Connection,
    *,
    user_text: str,
    assistant_reply: str,
    tool_names_used: list[str] | None = None,
    user_mood_energy: str = "neutral",
    had_error: bool = False,
) -> AvatarCue | None:
    """Gate 4: pick post-reply 2.5D expression/motion/FX via System One, Chat JSON, or heuristic."""
    cfg = await get_decision_config(db)
    if not cfg.avatar_director_enabled:
        return None
    caps = await get_avatar_capabilities(db)
    tools = tool_names_used or []
    clean_reply = (assistant_reply or "").replace("|||", " ").strip()[:400]
    style_hint = caps.persona_style.strip()[:300]
    state_text = "\n".join(
        part for part in (
            f"角色表演風格傾向：{style_hint}" if style_hint else "",
            f"使用者說：{(user_text or '').strip()[:200]}",
            f"夥伴回覆：{clean_reply}",
            f"剛執行工具：{', '.join(tools[:6])}" if tools else "",
            f"使用者情緒能量：{user_mood_energy}" if user_mood_energy != "neutral" else "",
            "狀態：本輪發生錯誤或異常" if had_error else "",
        ) if part
    )
    use_mock_chat = has_role_client_override("decision")

    if cfg.role_configured and not use_mock_chat and cfg.effective_protocol == "systemone":
        started = time.perf_counter()
        try:
            cue = await asyncio.wait_for(_run_systemone_avatar(db, caps, state_text), timeout=GATE4_TIMEOUT_SEC)
            record_trace("avatar_director", cue.latency_ms, f"[systemone] expr={cue.expression or 'none'} motion={cue.motion or 'none'} fx={len(cue.fx)}", fallback=False)
            return cue
        except (TimeoutError, DecisionClientError, Exception) as exc:  # noqa: BLE001 — Fail-Open
            ms = int((time.perf_counter() - started) * 1000)
            logger.warning("Gate 4 systemone failed (%dms), Fail-Open: %s", ms, exc)
            fb = heuristic_avatar_cue(caps, user_text=user_text, assistant_reply=clean_reply, tool_names_used=tools, user_mood_energy=user_mood_energy, had_error=had_error, latency_ms=ms)
            record_trace("avatar_director", ms, f"[heuristic] fail-open expr={fb.expression or 'none'} motion={fb.motion or 'none'}", fallback=True)
            return fb

    if cfg.role_configured:
        cue, ms, unsupported = await _run_chat_json_avatar(db, caps, state_text)
        if cue is None and unsupported and not use_mock_chat and cfg.api_protocol == "auto":
            try:
                cue = await asyncio.wait_for(_run_systemone_avatar(db, caps, state_text), timeout=GATE4_TIMEOUT_SEC)
                record_trace("avatar_director", cue.latency_ms, f"[systemone] expr={cue.expression or 'none'} motion={cue.motion or 'none'} fx={len(cue.fx)}", fallback=False)
                return cue
            except (TimeoutError, DecisionClientError, Exception):  # noqa: BLE001 — Fail-Open
                cue = None
        if cue is not None:
            record_trace("avatar_director", cue.latency_ms, f"[chat_json] expr={cue.expression or 'none'} motion={cue.motion or 'none'} fx={len(cue.fx)}", fallback=False)
            return cue
        fb = heuristic_avatar_cue(caps, user_text=user_text, assistant_reply=clean_reply, tool_names_used=tools, user_mood_energy=user_mood_energy, had_error=had_error, latency_ms=ms)
        record_trace("avatar_director", ms, f"[heuristic] fail-open expr={fb.expression or 'none'} motion={fb.motion or 'none'}", fallback=True)
        return fb

    cue = heuristic_avatar_cue(caps, user_text=user_text, assistant_reply=clean_reply, tool_names_used=tools, user_mood_energy=user_mood_energy, had_error=had_error)
    record_trace("avatar_director", 0, f"[heuristic] expr={cue.expression or 'none'} motion={cue.motion or 'none'}", fallback=False)
    return cue
