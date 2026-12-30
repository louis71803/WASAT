"""Opportunistic interest share engine with >=8/10 editorial gate, single-item policy, and URL guard."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta
from typing import Any

import aiosqlite

from app.agent.daily_rotation import append_proactive_message_to_daily_conversation
from app.agent.persona import DEFAULT_PERSONA_MD, get_active_persona_row, get_local_now
from app.core.config import get_settings
from app.core.events import ProactiveMessageEvent, event_bus
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_role
from app.notifications.service import create_notification
from app.presence.engine import presence_engine
from app.proactive.context_guard import evaluate_active_schedule_busy
from app.proactive.helpers import resolve_proactive_avatar_mood
from app.proactive.interest_feedback import bind_interest_feedback_events
from app.proactive.open_loop_care import (
    RECENT_CHAT_GAP_MINUTES,
    RECENT_PROACTIVE_GAP_HOURS,
    RELAXED_IDLE_MIN_SEC,
    _parse_utc,
    _utc_now,
    _was_pomodoro_just_finished,
)
from app.proactive.service import get_proactive_config, is_in_quiet_hours
from app.scheduler.pomodoro import pomodoro_manager
from app.web_radar.config import WebRadarRuntimeConfig, get_web_radar_config
from app.web_radar.firewall import (
    extract_urls_from_text,
    normalize_url_key,
    wrap_untrusted_web_envelope,
)
from app.web_radar.interests import (
    count_shares_last_7_days,
    is_url_already_shared,
    list_interest_seeds,
    list_mature_interest_seeds,
    record_shared_topic,
    set_interest_seed_cooldown,
)
from app.web_radar.providers import perform_web_search

logger = logging.getLogger("proactive.interest_share")
WEB_RADAR_LAST_SHARE_AT_KEY = "web_radar_last_share_at"
SHARE_COOLDOWN_HOURS, EDITORIAL_MIN_SCORE = 18, 8.0
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)

__all__ = [
    "WEB_RADAR_LAST_SHARE_AT_KEY", "bind_interest_feedback_events",
    "compute_share_cooldown_hours", "evaluate_interest_share_window",
    "run_opportunistic_interest_share",
]


def compute_share_cooldown_hours(weekly_share_cap: int) -> int:
    """Compute dynamic inter-share cooldown hours from weekly_share_cap (0 = unlimited)."""
    if weekly_share_cap <= 0:
        return 4
    if weekly_share_cap <= 5:
        return 18
    return max(3, min(18, int(120 / weekly_share_cap)))


def _parse_editorial_json(raw: str) -> dict[str, Any] | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    m = _JSON_FENCE_RE.search(cleaned)
    cand = m.group(1).strip() if m else cleaned
    for text in (cand, cleaned):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    s, e = cand.find("{"), cand.rfind("}")
    if s != -1 and e > s:
        try:
            obj = json.loads(cand[s : e + 1])
            return obj if isinstance(obj, dict) else None
        except json.JSONDecodeError:
            return None
    return None


async def evaluate_interest_share_window(
    db: aiosqlite.Connection, *, now_utc: datetime | None = None
) -> tuple[bool, str, dict[str, Any] | None]:
    """Zero-token check for whether a natural break window allows sharing 1 fresh interest topic."""
    ref_utc = _utc_now(now_utc)
    web_cfg = await get_web_radar_config(db, include_secret=True)
    assert isinstance(web_cfg, WebRadarRuntimeConfig)
    if not web_cfg.enabled or not web_cfg.proactive_share_enabled:
        return False, "interest_share_disabled", None
    pro_cfg = await get_proactive_config(db)
    if not pro_cfg.proactive_enabled or not pro_cfg.feature_proactive_enabled:
        return False, "proactive_disabled", None

    tz_row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'timezone'")).fetchone()
    tz_name = (str(tz_row["value"]).strip() if tz_row else "") or get_settings().wasat_timezone
    now_local, _ = get_local_now(tz_name, now_utc=ref_utc)
    if is_in_quiet_hours(now_local, pro_cfg.quiet_start, pro_cfg.quiet_end):
        return False, "quiet_hours", None
    if web_cfg.weekly_share_cap > 0 and await count_shares_last_7_days(db, now_utc=ref_utc) >= web_cfg.weekly_share_cap:
        return False, "weekly_cap_reached", None

    cooldown_hours = compute_share_cooldown_hours(web_cfg.weekly_share_cap)
    last_row = await (await db.execute("SELECT value FROM app_settings WHERE key = ?", (WEB_RADAR_LAST_SHARE_AT_KEY,))).fetchone()
    last_share = _parse_utc(str(last_row["value"])) if last_row else None
    if last_share and (ref_utc - last_share) < timedelta(hours=cooldown_hours):
        return False, "share_cooldown", None

    notif_row = await (await db.execute("SELECT created_at FROM notifications WHERE source_type IN ('proactive', 'reminder') ORDER BY id DESC LIMIT 1")).fetchone()
    last_notif = _parse_utc(str(notif_row["created_at"])) if notif_row else None
    if last_notif and (ref_utc - last_notif) < timedelta(hours=RECENT_PROACTIVE_GAP_HOURS):
        return False, "recent_proactive_sent", None

    mature = await list_mature_interest_seeds(db, min_score=7.5, now_utc=ref_utc, limit=1)
    if not mature:
        return False, "no_mature_interest", None
    if pomodoro_manager.get_status().status == "running":
        return False, "pomodoro_running", None
    just_finished_pomo = await _was_pomodoro_just_finished(db, ref_utc)
    if not (await evaluate_active_schedule_busy(db, now_utc=ref_utc))[0]:
        return False, "busy_in_schedule", None

    msg_row = await (await db.execute("SELECT created_at FROM messages WHERE role IN ('user', 'assistant') ORDER BY id DESC LIMIT 1")).fetchone()
    last_msg = _parse_utc(str(msg_row["created_at"])) if msg_row else None
    if last_msg and (ref_utc - last_msg) < timedelta(minutes=RECENT_CHAT_GAP_MINUTES):
        return False, "recent_chat_active", None

    p_status = await presence_engine.get_status(db, now_utc=ref_utc)
    if p_status.config.presence_host_enabled or p_status.config.break_engine_enabled:
        if p_status.presence_state == "away":
            return False, "user_away_from_desk", None
        if p_status.is_fullscreen and p_status.config.break_pause_during_fullscreen:
            return False, "fullscreen_paused", None
        if not just_finished_pomo and p_status.idle_sec < RELAXED_IDLE_MIN_SEC:
            return False, "user_actively_typing", None
    return True, ("golden_window" if just_finished_pomo else "relaxed_window"), mature[0]


async def _pick_target_seed(
    db: aiosqlite.Connection, *, force: bool, seed_id: int | None, ref_utc: datetime
) -> tuple[bool, str, dict[str, Any] | None]:
    if not force:
        return await evaluate_interest_share_window(db, now_utc=ref_utc)
    if seed_id is not None:
        row = await (await db.execute("SELECT * FROM interest_seeds WHERE id = ?", (seed_id,))).fetchone()
        return (True, "forced", dict(row)) if row else (False, "seed_not_found", None)
    mature = await list_mature_interest_seeds(db, min_score=7.5, now_utc=ref_utc, limit=1)
    if mature:
        return True, "forced", mature[0]
    seeds = await list_interest_seeds(db, include_muted=False, limit=1)
    return (True, "forced", seeds[0]) if seeds else (False, "no_mature_interest", None)


async def run_opportunistic_interest_share(
    db: aiosqlite.Connection, *, force: bool = False, seed_id: int | None = None, now_utc: datetime | None = None
) -> dict[str, Any]:
    """Search clean public topic only, run >=8/10 editorial gate, and naturally share ONE verified link."""
    ref_utc = _utc_now(now_utc)
    allowed, window_reason, seed = await _pick_target_seed(db, force=force, seed_id=seed_id, ref_utc=ref_utc)
    if not allowed or seed is None:
        return {"shared": False, "status": "skipped", "reason": window_reason}

    sid, topic = int(seed["id"]), str(seed["topic"])
    try:
        execution = await perform_web_search(db, topic, limit=5, time_range="week")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Interest radar web search failed for %s: %s", topic, exc)
        return {"shared": False, "status": "skipped", "reason": "search_failed", "seed_id": sid, "topic": topic}

    fresh = [r for r in execution.results if not await is_url_already_shared(db, r.url)]
    if not fresh:
        await set_interest_seed_cooldown(db, sid, hours=24, now_utc=ref_utc)
        return {"shared": False, "status": "skipped", "reason": "no_fresh_candidates", "seed_id": sid, "topic": topic}

    envelope = wrap_untrusted_web_envelope(
        "\n\n".join(f"[{i}] {r.title}\nURL: {r.url}\n摘要: {r.snippet[:220]}" for i, r in enumerate(fresh)),
        source_label="interest_radar",
    )
    active_persona = await get_active_persona_row(db)
    active_pid = int(active_persona["id"]) if active_persona else 1
    raw_md = str(active_persona["content_md"]) if active_persona else DEFAULT_PERSONA_MD
    s_map = {str(r["key"]): str(r["value"]) for r in await (await db.execute("SELECT key, value FROM app_settings WHERE key IN ('user_name', 'bot_name')")).fetchall()}
    persona_md = raw_md.replace("{{USER_NAME}}", s_map.get("user_name") or "Master").replace("{{BOT_NAME}}", s_map.get("bot_name") or "W.A.S.A.T.")
    sys_msg = (
        f"{persona_md}\n\n## Interest Radar Editorial Gate (Strict Single-Item)\n"
        "從外部候選挑出【唯一 1 則】最有趣新鮮的公開內容給 0-10 分；若 < 8 分請誠實給低分不硬推。"
        "若 >= 8 分，以你的人設口吻寫 1-2 顆短氣泡（可用 `|||` 分段），先講主觀感想再自然附該則原始 URL。"
        "嚴禁報表清單與偽造網址。僅輸出嚴格 JSON："
        '{"selected_index": 0, "score": 8.5, "reason": "簡短理由", "message": "自然分享訊息含候選URL"}'
    )
    usr_msg = f"興趣大類：{topic}\n本機背景情境（僅供串聯口氣）：{str(seed.get('source_hint') or '').strip() or '無'}\n\n{envelope}"
    try:
        llm = await get_llm_client_for_role(db, "worker")
        resp = await llm.chat(messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}], tools=None, temperature=0.5)
    except (LLMConfigurationError, OSError, RuntimeError, ValueError, TimeoutError) as exc:
        logger.warning("Interest share editorial LLM unavailable: %s", exc)
        return {"shared": False, "status": "skipped", "reason": "llm_unavailable", "seed_id": sid, "topic": topic}

    parsed = _parse_editorial_json(resp.content)
    try:
        score, idx = float((parsed or {}).get("score", 0.0)), int((parsed or {}).get("selected_index", -1))
    except (TypeError, ValueError):
        score, idx = 0.0, -1
    message = str((parsed or {}).get("message") or "").strip()
    if parsed is None or score < EDITORIAL_MIN_SCORE or not (0 <= idx < len(fresh)) or not message:
        await set_interest_seed_cooldown(db, sid, hours=24, now_utc=ref_utc)
        return {"shared": False, "status": "skipped", "reason": "editorial_gate_rejected", "score": score, "seed_id": sid, "topic": topic}

    allowed_keys = {normalize_url_key(c.url) for c in fresh if normalize_url_key(c.url)}
    found_urls, chosen = extract_urls_from_text(message), fresh[idx]
    chosen_key = normalize_url_key(chosen.url)
    if not found_urls or any(u not in allowed_keys for u in found_urls) or (chosen_key and chosen_key not in found_urls):
        await set_interest_seed_cooldown(db, sid, hours=24, now_utc=ref_utc)
        return {"shared": False, "status": "skipped", "reason": "unverified_url_blocked", "seed_id": sid, "topic": topic}

    title_label = f"新鮮事：{topic[:11]}"
    avatar_mood = await resolve_proactive_avatar_mood(db, title_label, message)
    notif = await create_notification(db, "proactive", title_label, message, source_id=sid, avatar_mood=avatar_mood, ttl_hours=12, now_utc=ref_utc)
    conv_id, msg_id = await append_proactive_message_to_daily_conversation(db, message, now_utc=ref_utc, persona_id=active_pid)
    shared_row = await record_shared_topic(db, url=chosen.url, title=chosen.title, topic=topic, persona_id=active_pid, notification_id=notif.id, message_id=msg_id, now_utc=ref_utc)
    web_cfg = await get_web_radar_config(db, include_secret=True)
    assert isinstance(web_cfg, WebRadarRuntimeConfig)
    seed_cooldown_hours = min(72, max(12, compute_share_cooldown_hours(web_cfg.weekly_share_cap) * 3))
    await set_interest_seed_cooldown(db, sid, hours=seed_cooldown_hours, now_utc=ref_utc)
    await db.execute(
        "INSERT INTO app_settings (key, value, is_secret, updated_at) VALUES (?, ?, 0, datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')",
        (WEB_RADAR_LAST_SHARE_AT_KEY, ref_utc.strftime("%Y-%m-%dT%H:%M:%SZ")),
    )
    await db.commit()
    await event_bus.publish(ProactiveMessageEvent(
        rule_id=0, rule_name=title_label, conversation_id=conv_id, message_id=msg_id,
        notification_id=notif.id, content=message, avatar_mood=avatar_mood, chat_push=True, persona_id=active_pid,
    ))
    return {
        "shared": True, "status": "triggered", "reason": window_reason, "seed_id": sid,
        "shared_topic_id": int(shared_row["id"]), "topic": topic, "url": chosen.url, "title": chosen.title,
        "score": score, "notification_id": notif.id, "conversation_id": conv_id, "message_id": msg_id, "content": message,
    }
