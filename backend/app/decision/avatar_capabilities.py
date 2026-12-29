"""Dynamic .iki avatar capability registry persisted in SQLite app_settings with memory cache."""

from __future__ import annotations

import json
import logging

import aiosqlite

from app.decision.avatar_schemas import (
    VALID_OUTER_PARTICLES,
    AvatarCapabilitiesPayload,
    AvatarCapabilityItem,
)

logger = logging.getLogger("decision.avatar_capabilities")

AVATAR_CAPABILITIES_SETTING_KEY = "decision_avatar_capabilities_json"

_DEFAULT_EXPRESSIONS: tuple[tuple[str, str, str], ...] = (
    ("smile", "微笑", "友善、輕鬆、開心回應或日常問候"),
    ("laugh", "開心大笑", "非常高興、慶祝完成記帳/打卡/目標或爆笑回應"),
    ("wink", "眨眼", "俏皮、默契提示或輕鬆打趣"),
    ("angry", "生氣", "認真吐槽、生氣抗議或提醒對方別亂來"),
    ("sad", "失落", "難過、遺憾、同情或表達惋惜"),
    ("surprised", "驚訝", "意外發現、震驚或突發狀況"),
    ("shy", "害羞", "被誇獎、不好意思或略帶羞怯"),
    ("nervous", "緊張", "擔心出錯、猶豫不安或捏把冷汗"),
    ("relieved", "安心", "溫柔安慰、鬆一口氣或鼓勵好好休息"),
    ("smug", "得意壞笑", "自信自豪、小得意或略帶炫耀的語氣"),
    ("unimpressed", "無語", "吐槽敷衍、無奈翻白眼或對偷懶感到無言"),
    ("squeeze", "緊閉擠眼", "害羞逃避、被戳中痛點或可愛撒嬌"),
    ("disgusted", "嫌棄驚駭", "強烈吐槽、嫌棄誇張行徑或傻眼"),
    ("panic", "爆笑慌張", "手忙腳亂、急忙解釋、出錯驚慌或大反應"),
    ("tsundere", "傲嬌嘟嘴", "嘴硬心軟、哼一聲假裝不在意或傲嬌關心"),
    ("playful", "得意貓嘴", "古靈精怪、抓包調侃或俏皮開玩笑"),
)

_EXTENDED_EXPRESSIONS: tuple[tuple[str, str, str], ...] = (
    ("smile_closed", "閉口微笑", "平靜溫柔的日常閉口微笑或專注傾聽"),
    ("fang_happy", "虎牙燦笑", "元氣滿滿的招牌虎牙笑、開心應援或完成小任務"),
    ("teary_joy", "感動淚笑", "達成習慣連勝或重要里程碑時超級感動慶祝"),
    ("wink_L", "左眨眼", "俏皮左眼眨眼、默契暗示或輕快調侃"),
    ("shy_love", "心動羞怯", "被真誠稱讚或偏愛時臉紅心動"),
    ("love", "滿眼愛心", "深深肯定、溫暖寵溺或熱情應援"),
    ("starry", "星星眼", "超級期待、閃亮興奮或慶祝里程碑"),
    ("dizzy", "頭暈目眩", "一口氣處理大量檔案、長篇 PDF 或資訊過載"),
    ("crying", "淚眼大哭", "誇張委屈撒嬌、心疼或大受感動"),
    ("yummy", "嘴饞美味", "美食雷達啟動、聊到美食或餐飲記帳嘴饞發亮"),
    ("mischievous", "小惡魔壞笑", "看穿心思、古靈精怪捉弄對方或開玩笑"),
    ("teary_tease", "淚眼吐舌", "邊笑邊調皮吐舌、無奈又好笑地戲精調侃"),
)

_DEFAULT_MOTIONS: tuple[tuple[str, str, str], ...] = (
    ("Nod", "點頭", "同意、確認完成、肯定回應"),
    ("Shake", "搖頭", "否定、無奈吐槽、嫌棄或勸阻"),
    ("Tilt", "歪頭", "好奇、溫柔關心、傾聽或提問"),
    ("Flinch", "嚇一跳", "驚訝、慌張、出錯或突然反應"),
    ("Bounce", "雀躍彈跳", "非常開心、慶祝打卡/記帳/達成目標"),
    ("Droop", "垂頭失落", "失落、遺憾、心疼或疲憊嘆氣"),
    ("Wink", "單眼俏皮", "調皮眨眼、打趣或默契暗示"),
    ("Giggle", "輕笑", "害羞輕笑、偷笑或俏皮微笑"),
    ("Bow", "鞠躬", "鄭重感謝、致意或禮貌致歉"),
    ("TurnAway", "傲嬌別頭", "傲嬌嘴硬、假裝生氣或害羞別開視線"),
)

_DEFAULT_FX: tuple[tuple[str, str, str], ...] = (
    ("ParamFxGloomMid", "陰影(輕)", "輕微無奈、小失落或淡淡吐槽"),
    ("ParamFxGloomHeavy", "陰影(重)", "強烈無語、沉重打擊、極度嫌棄或絕望吐槽"),
    ("ParamFxSweatSingle", "冷汗(單)", "輕微尷尬、小小慌張或擦汗無奈"),
    ("ParamFxSweatDouble", "冷汗(雙)", "極度慌張、爆汗解釋、明顯出錯或大吃一驚"),
    ("ParamFxAngerVein", "額角青筋", "生氣爆氣、嚴厲吐槽或被惹毛抗議"),
)

DEFAULT_AVATAR_CAPABILITIES = AvatarCapabilitiesPayload(
    pack_id="default",
    pack_name="預設 2.5D 角色",
    expressions=[AvatarCapabilityItem(id=i, label=lbl, cue=cue) for i, lbl, cue in _DEFAULT_EXPRESSIONS],
    motions=[AvatarCapabilityItem(id=i, label=lbl, cue=cue) for i, lbl, cue in _DEFAULT_MOTIONS],
    loops=["Idle", "Listening", "Thinking", "Swaying"],
    fx_params=[AvatarCapabilityItem(id=i, label=lbl, cue=cue) for i, lbl, cue in _DEFAULT_FX],
    outer_particles=list(VALID_OUTER_PARTICLES),
)

_DEFAULT_EXPR_MAP = {
    i.lower(): (lbl, cue) for i, lbl, cue in (*_DEFAULT_EXPRESSIONS, *_EXTENDED_EXPRESSIONS)
}
_DEFAULT_MOTION_MAP = {i.lower(): (lbl, cue) for i, lbl, cue in _DEFAULT_MOTIONS}
_DEFAULT_FX_MAP = {i.lower(): (lbl, cue) for i, lbl, cue in _DEFAULT_FX}

_CACHED_CAPABILITIES: AvatarCapabilitiesPayload | None = None


def clear_avatar_capabilities_cache() -> None:
    """Reset cached avatar capabilities (for test isolation)."""
    global _CACHED_CAPABILITIES
    _CACHED_CAPABILITIES = None


def _normalize_items(
    items: list[AvatarCapabilityItem],
    defaults: dict[str, tuple[str, str]],
    *,
    excluded_lower: set[str] | None = None,
) -> list[AvatarCapabilityItem]:
    seen: set[str] = set()
    blocked = excluded_lower or set()
    normalized: list[AvatarCapabilityItem] = []
    for item in items:
        clean_id = item.id.strip()
        if not clean_id:
            continue
        key = clean_id.lower()
        if key in seen or key in blocked:
            continue
        seen.add(key)
        def_lbl, def_cue = defaults.get(key, ("", ""))
        label = item.label.strip() or def_lbl or clean_id
        cue = item.cue.strip() or def_cue or f"自訂表情或動作：{clean_id}"
        raw_dm = (item.default_motion or "").strip() or None
        default_motion = None if (raw_dm and raw_dm.lower() in blocked) else raw_dm
        normalized.append(
            AvatarCapabilityItem(id=clean_id, label=label, cue=cue, default_motion=default_motion)
        )
    return normalized


def normalize_capabilities(payload: AvatarCapabilitiesPayload) -> AvatarCapabilitiesPayload:
    """Deduplicate capability entries, drop disabled_motions, and backfill missing cues."""
    disabled_motions: list[str] = []
    disabled_lower: set[str] = set()
    for raw_m in payload.disabled_motions:
        clean_m = raw_m.strip()
        if clean_m and clean_m.lower() not in disabled_lower:
            disabled_lower.add(clean_m.lower())
            disabled_motions.append(clean_m)

    loops = [lp.strip() for lp in payload.loops if lp.strip()]
    if not any(lp.lower() == "idle" for lp in loops):
        loops = ["Idle", *loops]
    particles = [p for p in payload.outer_particles if p in VALID_OUTER_PARTICLES]
    if "none" not in particles:
        particles = ["none", *particles]
    return AvatarCapabilitiesPayload(
        pack_id=payload.pack_id.strip() or "default",
        pack_name=payload.pack_name.strip() or payload.pack_id.strip() or "default",
        persona_style=payload.persona_style.strip(),
        disabled_motions=disabled_motions,
        expressions=_normalize_items(payload.expressions, _DEFAULT_EXPR_MAP),
        motions=_normalize_items(payload.motions, _DEFAULT_MOTION_MAP, excluded_lower=disabled_lower),
        loops=loops,
        fx_params=_normalize_items(payload.fx_params, _DEFAULT_FX_MAP),
        outer_particles=particles,
    )


async def save_avatar_capabilities(
    db: aiosqlite.Connection,
    payload: AvatarCapabilitiesPayload,
) -> AvatarCapabilitiesPayload:
    """Normalize, persist to app_settings, and cache active .iki avatar capabilities."""
    global _CACHED_CAPABILITIES
    clean = normalize_capabilities(payload)
    serialized = clean.model_dump_json()
    await db.execute(
        "INSERT INTO app_settings (key, value, is_secret, updated_at) VALUES (?, ?, 0, datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')",
        (AVATAR_CAPABILITIES_SETTING_KEY, serialized),
    )
    await db.commit()
    _CACHED_CAPABILITIES = clean
    return clean


async def get_avatar_capabilities(db: aiosqlite.Connection) -> AvatarCapabilitiesPayload:
    """Return cached or SQLite-stored .iki capabilities, falling back to built-in defaults."""
    global _CACHED_CAPABILITIES
    if _CACHED_CAPABILITIES is not None:
        return _CACHED_CAPABILITIES
    row = await (
        await db.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (AVATAR_CAPABILITIES_SETTING_KEY,),
        )
    ).fetchone()
    if row and str(row["value"]).strip():
        try:
            parsed = AvatarCapabilitiesPayload.model_validate(json.loads(str(row["value"])))
            _CACHED_CAPABILITIES = normalize_capabilities(parsed)
            return _CACHED_CAPABILITIES
        except Exception as exc:  # noqa: BLE001 — degrade safely to defaults on malformed JSON
            logger.debug("Ignoring malformed cached avatar capabilities JSON: %s", exc)
    return DEFAULT_AVATAR_CAPABILITIES
