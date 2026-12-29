"""Whitelist sanitizer and zero-cost Chinese semantic heuristic fallback for Gate 4."""

from __future__ import annotations

from typing import Any

from app.decision.avatar_schemas import (
    VALID_OUTER_PARTICLES,
    AvatarCapabilitiesPayload,
    AvatarCue,
    OuterParticleKind,
)

_CELEBRATION_TOOLS = frozenset({
    "propose_transaction", "confirm_transaction", "log_habit",
    "create_schedule", "complete_schedule", "acknowledge_notification",
})


def _case_map(ids: list[str]) -> dict[str, str]:
    return {item.lower(): item for item in ids if item}


def _pick_first(cmap: dict[str, str], candidates: tuple[str, ...]) -> str | None:
    for cand in candidates:
        found = cmap.get(cand.lower())
        if found:
            return found
    return None


def sanitize_avatar_cue(
    caps: AvatarCapabilitiesPayload,
    *,
    expression: str | None,
    motion: str | None,
    loop: str | None = None,
    fx: dict[str, Any] | None = None,
    outer_particle: str | None = "none",
    hold_ms: int = 4500,
    confidence: float = 0.0,
    source: str = "heuristic",
    latency_ms: int = 0,
) -> AvatarCue:
    """Strictly whitelist expression/motion/loop/fx IDs against active .iki capabilities."""
    disabled_motion_set = {m.strip().lower() for m in caps.disabled_motions if m.strip()}
    expr_map = _case_map([e.id for e in caps.expressions])
    motion_map = _case_map([m.id for m in caps.motions if m.id.strip().lower() not in disabled_motion_set])
    loop_map = _case_map(caps.loops)
    fx_map = _case_map([f.id for f in caps.fx_params])

    clean_expr = expr_map.get(expression.strip().lower()) if isinstance(expression, str) and expression.strip() else None
    clean_motion = motion_map.get(motion.strip().lower()) if isinstance(motion, str) and motion.strip() else None
    clean_loop = loop_map.get(loop.strip().lower()) if isinstance(loop, str) and loop.strip() else None

    clean_fx: dict[str, float] = {}
    if isinstance(fx, dict):
        for k, raw_v in fx.items():
            exact_k = fx_map.get(str(k).strip().lower())
            if not exact_k:
                continue
            try:
                val = max(0.0, min(1.0, float(raw_v)))
            except (TypeError, ValueError):
                continue
            if val >= 0.05:
                clean_fx[exact_k] = round(val, 2)

    raw_p = (outer_particle or "none").strip().lower()
    particle: OuterParticleKind = raw_p if raw_p in VALID_OUTER_PARTICLES else "none"  # type: ignore[assignment]
    try:
        clamped_hold = max(1500, min(10000, int(hold_ms)))
    except (TypeError, ValueError):
        clamped_hold = 4500
    try:
        clamped_conf = max(0.0, min(1.0, float(confidence)))
    except (TypeError, ValueError):
        clamped_conf = 0.0
    valid_src = source if source in ("systemone", "chat_json", "heuristic", "fallback") else "heuristic"
    return AvatarCue(
        expression=clean_expr,
        motion=clean_motion,
        loop=clean_loop,
        fx=clean_fx,
        outer_particle=particle,
        hold_ms=clamped_hold,
        confidence=clamped_conf,
        source=valid_src,  # type: ignore[arg-type]
        latency_ms=max(0, int(latency_ms)),
    )


def heuristic_avatar_cue(
    caps: AvatarCapabilitiesPayload,
    *,
    user_text: str,
    assistant_reply: str,
    tool_names_used: list[str],
    user_mood_energy: str,
    had_error: bool,
    latency_ms: int = 0,
) -> AvatarCue:
    """Zero-cost Chinese semantic fallback filtered strictly through active .iki capabilities."""
    disabled_motion_set = {m.strip().lower() for m in caps.disabled_motions if m.strip()}
    expr_map = _case_map([e.id for e in caps.expressions])
    motion_map = _case_map([m.id for m in caps.motions if m.id.strip().lower() not in disabled_motion_set])
    reply = assistant_reply
    combined = f"{user_text}\n{reply}"

    expr: str | None = None
    motion: str | None = None
    particle: OuterParticleKind = "none"
    hold_ms = 4500

    if had_error or any(k in reply for k in ("失敗", "錯誤", "糟糕", "居然", "！？")):
        expr = _pick_first(expr_map, ("surprised", "panic", "nervous"))
        motion = _pick_first(motion_map, ("Flinch", "Shake"))
    elif any(k in reply for k in ("哼", "才不是", "才、才不是", "吾乃", "爆裂", "不客氣")):
        expr = _pick_first(expr_map, ("tsundere", "smug", "shy"))
        motion = _pick_first(motion_map, ("TurnAway", "Tilt"))
    elif any(k in reply for k in ("好暈", "眼花", "好多頁", "太長了", "頭暈")):
        expr = _pick_first(expr_map, ("dizzy", "squeeze", "unimpressed"))
        motion = _pick_first(motion_map, ("Shake", "Droop"))
    elif any(k in combined for k in ("好吃", "拉麵", "晚餐", "喝咖啡", "嘴饞", "美食", "甜點")):
        expr = _pick_first(expr_map, ("yummy", "fang_happy", "laugh", "smile"))
        motion = _pick_first(motion_map, ("Tilt", "Bounce"))
        particle = "sparkle"
    elif any(k in reply for k in ("太強了", "連勝", "達標", "感動", "恭喜")):
        expr = _pick_first(expr_map, ("teary_joy", "starry", "fang_happy", "laugh", "smile"))
        motion = _pick_first(motion_map, ("Bounce", "Nod"))
        particle = "sparkle"
    elif any(k in reply for k in ("嘻嘻", "嘿嘿", "捉弄", "偷懶", "抓包", "喵")):
        expr = _pick_first(expr_map, ("mischievous", "playful", "wink", "smug"))
        motion = _pick_first(motion_map, ("Giggle", "Tilt"))
    elif any(k in reply for k in ("無語", "真是的", "又忘了", "嘆氣", "暈")):
        expr = _pick_first(expr_map, ("unimpressed", "disgusted", "sad"))
        motion = _pick_first(motion_map, ("Shake", "Droop"))
    elif any(k in reply for k in ("嗚嗚", "好委屈", "哭哭")):
        expr = _pick_first(expr_map, ("crying", "teary_tease", "sad"))
        motion = _pick_first(motion_map, ("Droop", "Shake"))
    elif user_mood_energy in ("tired_low", "stressed") or any(k in reply for k in ("辛苦了", "休息", "沒關係", "加油", "抱")):
        expr = _pick_first(expr_map, ("relieved", "smile"))
        motion = _pick_first(motion_map, ("Tilt", "Nod"))
    elif any(k in combined for k in ("謝謝誇獎", "害羞", "臉紅", "過獎")):
        expr = _pick_first(expr_map, ("shy_love", "shy", "squeeze", "smile"))
        motion = _pick_first(motion_map, ("Giggle", "Tilt"))
        particle = "heart"
    elif any(t in _CELEBRATION_TOOLS for t in tool_names_used) or any(k in reply for k in ("完成", "太棒了", "讚", "已記錄", "已新增")):
        expr = _pick_first(expr_map, ("fang_happy", "laugh", "smile"))
        motion = _pick_first(motion_map, ("Bounce", "Nod"))
        particle = "sparkle"
    else:
        expr = _pick_first(expr_map, ("smile",))
        motion = _pick_first(motion_map, ("Nod",))
        hold_ms = 4200

    return sanitize_avatar_cue(
        caps,
        expression=expr,
        motion=motion,
        outer_particle=particle,
        hold_ms=hold_ms,
        confidence=0.65,
        source="heuristic",
        latency_ms=latency_ms,
    )
