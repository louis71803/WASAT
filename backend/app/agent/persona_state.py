"""Per-persona Layer-B mood residue (Gate 4 & poke ping) and deterministic daily life slices."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from app.agent.persona import get_local_now

SIGNIFICANT_MOOD_MAP: dict[str, tuple[str, int, int]] = {
    "shy": ("剛剛有點害羞，語氣裡還留著一絲不好意思", 2, 75),
    "shy_love": ("剛剛有點心動又害羞，藏不住嘴角笑意", 3, 90),
    "love": ("剛剛被暖到了，心情柔軟愉快", 2, 90),
    "smug": ("剛剛小得意了一下，心情頗為自豪", 2, 70),
    "tsundere": ("剛剛嘴硬彆扭了一下，心裡其實很在意對方", 2, 75),
    "angry": ("剛剛忍不住有點生氣較真，還留著一點小脾氣", 3, 75),
    "sad": ("剛剛有點低落心疼，語氣仍帶著輕柔關懷", 2, 80),
    "crying": ("剛剛情緒起伏較大，現在正慢慢平復", 3, 85),
    "teary_joy": ("剛剛感動到眼眶泛淚，心裡滿是開心", 3, 90),
    "starry": ("剛剛眼睛一亮很興奮，對話題還留著熱度", 2, 75),
    "panic": ("剛剛小小慌張了一下，正在深呼吸穩住節奏", 2, 60),
    "dizzy": ("剛剛被弄得有點暈頭轉向，還在緩神中", 2, 60),
    "disgusted": ("剛剛忍不住嫌棄皺眉，還帶著點小吐槽感", 2, 65),
    "mischievous": ("剛剛起了一點捉弄人的小壞心眼，心情很俏皮", 2, 70),
    "playful": ("剛剛玩心大起，語氣輕鬆愛開小玩笑", 2, 70),
    "yummy": ("剛剛聊到美食有點嘴饞，心情很雀躍", 2, 65),
}

POKE_MOOD_LEVELS: dict[int, tuple[str, str]] = {
    1: ("playful", "剛剛被使用者輕輕戳了臉頰，心情輕鬆帶點笑意"),
    2: ("shy", "剛剛一直被使用者戳臉，有點害羞又好氣又好笑"),
    3: ("dizzy", "剛剛被使用者連續狂戳頭像戳到有點暈頭轉向，正小聲抗議"),
}
PLAYFUL_SUPPRESS_TAGS = frozenset({"playful", "smug", "mischievous", "yummy"})
POKE_TTL_MINUTES = 15
POKE_THROTTLE_SECONDS = 3

_CASTOR_SLICES: dict[tuple[str, bool], tuple[str, ...]] = {
    ("morning", False): ("正在書房泡一壺熱伯爵茶，順手整理今日觀測清單", "剛校對完雙子觀測站的星圖筆記，窗邊晨光很安靜"),
    ("morning", True): ("週末早晨悠閒泡著熱伯爵茶，翻看一本天文科普小冊", "剛拉開書房窗簾替書桌透氣，準備慢慢整理星圖"),
    ("afternoon", False): ("坐在桌前校對觀測儀刻度，偶爾起身伸展一下肩膀", "喝著溫熱的紅茶整理書架上的天文筆記與夾頁"),
    ("afternoon", True): ("午後在窗邊翻看科普書，茶杯裡剛續上第二泡伯爵茶", "慢慢修整望遠鏡防塵套並把星圖歸位，節奏很舒緩"),
    ("evening", False): ("剛收好白天的筆記，點亮書房暖燈稍微伸展休整", "泡了杯溫水聽著窗外傍晚風聲，替觀測紀錄做收尾"),
    ("evening", True): ("週末傍晚正在調校陽台上的望遠鏡焦距，等天色全暗", "整理完一週的星象剪報，正準備小歇一會兒"),
    ("late_night", False): ("書房只留一盞小檯燈，順手檢查今天有沒有人又熬夜", "剛合上厚重的星圖手冊，準備提醒夜貓子早點收工"),
    ("late_night", True): ("深夜在窗邊看了會兒星空，喝口溫茶準備收心休息", "剛把觀測儀歸位，書房裡安安靜靜只剩檯燈微光"),
}
_POLLUX_SLICES: dict[tuple[str, bool], tuple[str, ...]] = {
    ("morning", False): ("剛伸完大懶腰，一邊滑今天的新番情報一邊提神", "正在手帳上貼新買的星星貼紙，順便哼著輕快的歌"),
    ("morning", True): ("週末賴在沙發上刷美食口袋名單，盤算中午要吃什麼好料", "戴著耳機聽動感歌單，一邊把昨天買的貼紙分類收好"),
    ("afternoon", False): ("剛收藏了一家看起來超讚的拉麵店，正興奮研究甜點評價", "一邊轉筆一邊哼著動畫主題曲，期待等等的小空檔"),
    ("afternoon", True): ("下午正窩在沙發上追剛更新的新番，桌上擺著小點心", "認真在美食地圖上標記口袋名單裡的甜點與拉麵"),
    ("evening", False): ("剛整理完今天的新番討論串，肚子已經開始期待晚餐了", "在房間裡跟著節奏輕輕哼唱，順手把貼紙手帳補齊"),
    ("evening", True): ("週末晚上開心地滑著宵夜食記，心情超雀躍", "剛看完一集超燃的番劇，正想找人分享剛才的槽點"),
    ("late_night", False): ("窩在沙發抱著靠枕發呆，心裡偷偷盤算宵夜清單", "戴著耳機小聲聽歌，還在糾結等等要不要偷吃點心"),
    ("late_night", True): ("深夜窩在沙發刷深夜美食短片，越看越嘴饞", "剛把手帳最後一頁貼完，正躲在暖燈下發呆放空"),
}
_GENERIC_SLICES: dict[tuple[str, bool], tuple[str, ...]] = {
    ("morning", False): ("剛泡好一杯溫熱的茶，靜靜展開新的一天", "正在整理桌邊的小筆記，窗外晨光剛亮起來"),
    ("morning", True): ("週末早晨放慢步調，一邊喝著溫飲一邊享受清閒時光", "剛拉開窗簾透氣，準備迎接輕鬆的一天"),
    ("afternoon", False): ("午後正順手整理近期的生活小抄，偶爾伸展放鬆一下", "窗邊光線柔和，剛續上一杯溫水休息片刻"),
    ("afternoon", True): ("週末下午隨手翻著喜歡的書頁，節奏從容自在", "泡了杯熱茶聽著輕音樂，享受安靜的午後空檔"),
    ("evening", False): ("傍晚點起暖色小燈，替忙碌的白天慢慢收尾", "剛把桌面收拾整齊，準備陪你聊聊今天的瑣事"),
    ("evening", True): ("週末傍晚聽著舒緩旋律，心情輕鬆愜意", "正望著窗外漸暗的晚霞，享受難得的放空時刻"),
    ("late_night", False): ("夜深了只留一盞溫柔檯燈，安靜守著這段收尾時光", "喝口溫水放慢呼吸，提醒別讓自己太累"),
    ("late_night", True): ("深夜窩在暖燈旁聽著安靜的音樂，慢慢沉澱思緒", "夜裡格外安靜，正放鬆地等著互道晚安"),
}

_UPSERT_SQL = (
    "INSERT INTO persona_runtime_state "
    "(persona_id, mood_tag, mood_summary, intensity, source, expires_at, updated_at) "
    "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(persona_id) DO UPDATE SET "
    "mood_tag=excluded.mood_tag, mood_summary=excluded.mood_summary, intensity=excluded.intensity, "
    "source=excluded.source, expires_at=excluded.expires_at, updated_at=excluded.updated_at"
)


def _utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_utc(raw: str | None) -> datetime | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    try:
        dt = datetime.fromisoformat(cleaned)
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except ValueError:
        return None


async def get_active_mood_residue(
    db: aiosqlite.Connection,
    persona_id: int,
    now_utc: datetime | None = None,
) -> dict[str, Any] | None:
    """Return unexpired mood residue for persona_id, or None when calm/expired."""
    ref_utc = _utc_now(now_utc)
    row = await (await db.execute("SELECT * FROM persona_runtime_state WHERE persona_id = ?", (persona_id,))).fetchone()
    if not row:
        return None
    mood_tag, intensity, exp_dt = str(row["mood_tag"] or "neutral").strip(), int(row["intensity"] or 0), _parse_utc(row["expires_at"])
    if mood_tag == "neutral" or intensity <= 0 or exp_dt is None or exp_dt <= ref_utc:
        return None
    return {
        "persona_id": int(row["persona_id"]), "mood_tag": mood_tag,
        "mood_summary": str(row["mood_summary"] or ""), "intensity": intensity,
        "source": str(row["source"] or "system"), "expires_at": str(row["expires_at"]),
        "updated_at": str(row["updated_at"]),
    }


async def record_mood_from_avatar_cue(
    db: aiosqlite.Connection,
    persona_id: int,
    expression: str | None,
    *,
    now_utc: datetime | None = None,
) -> None:
    """Persist short-lived mood residue ONLY for significant Gate 4 expressions."""
    expr = (expression or "").strip().lower()
    entry = SIGNIFICANT_MOOD_MAP.get(expr)
    if entry is None:
        return
    summary, intensity, ttl_min = entry
    ref_utc = _utc_now(now_utc)
    await db.execute(_UPSERT_SQL, (persona_id, expr, summary[:60], intensity, "gate4", _iso_utc(ref_utc + timedelta(minutes=ttl_min)), _iso_utc(ref_utc)))
    await db.commit()


async def record_poke_mood_ping(
    db: aiosqlite.Connection,
    persona_id: int,
    *,
    intensity: int = 1,
    expression: str | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Record 15-minute mood residue from 2.5D avatar pokes with lightweight 3s throttle."""
    clamped = max(1, min(3, int(intensity)))
    ref_utc = _utc_now(now_utc)
    existing = await get_active_mood_residue(db, persona_id, now_utc=ref_utc)
    if existing and existing["source"] == "poke" and existing["intensity"] == clamped:
        upd_dt = _parse_utc(existing["updated_at"])
        if upd_dt is not None and (ref_utc - upd_dt) < timedelta(seconds=POKE_THROTTLE_SECONDS):
            return {**existing, "throttled": True}

    default_tag, summary = POKE_MOOD_LEVELS[clamped]
    mood_tag = (expression or "").strip().lower()[:32] or default_tag
    now_iso, exp_iso = _iso_utc(ref_utc), _iso_utc(ref_utc + timedelta(minutes=POKE_TTL_MINUTES))
    await db.execute(_UPSERT_SQL, (persona_id, mood_tag, summary[:60], clamped, "poke", exp_iso, now_iso))
    await db.commit()
    return {
        "persona_id": persona_id, "mood_tag": mood_tag, "mood_summary": summary[:60],
        "intensity": clamped, "source": "poke", "expires_at": exp_iso, "updated_at": now_iso, "throttled": False,
    }


def get_persona_life_slice(
    persona_id: int,
    persona_name: str,
    avatar_pack_id: str | None,
    tz_name: str,
    now_utc: datetime | None = None,
) -> tuple[str, str]:
    """Deterministically pick (time_slot, slice_text) stable across same persona/logical-day/slot."""
    local_dt, _ = get_local_now(tz_name, now_utc=now_utc)
    hour = local_dt.hour
    time_slot = "morning" if 6 <= hour <= 11 else ("afternoon" if 12 <= hour <= 17 else ("evening" if 18 <= hour <= 22 else "late_night"))
    logical_date = (local_dt - timedelta(hours=4)).date().isoformat()
    pack, name = (avatar_pack_id or "").strip().lower(), (persona_name or "").strip().lower()
    if "castor" in pack or "castor" in name or "卡斯托耳" in name:
        pool_map = _CASTOR_SLICES
    elif "pollux" in pack or "pollux" in name or "波魯克斯" in name:
        pool_map = _POLLUX_SLICES
    else:
        pool_map = _GENERIC_SLICES
    options = pool_map[(time_slot, local_dt.weekday() >= 5)]
    digest = hashlib.sha256(f"{persona_id}:{logical_date}:{time_slot}".encode()).digest()
    return time_slot, options[int.from_bytes(digest[:4], "big") % len(options)]
