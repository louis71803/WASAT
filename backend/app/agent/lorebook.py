"""Zero-token lightweight Lorebook matching, CRUD, and idempotent official twins lore seeding."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import aiosqlite

VALID_TIME_SLOTS = ("", "morning", "afternoon", "evening", "late_night")

_CASTOR_LORE: tuple[tuple[str, tuple[str, ...], str, str, int], ...] = (
    ("雙子觀測站與望遠鏡", ("星星", "天文", "雙子", "望遠鏡", "宇宙"), "", "平時在雙子觀測站校對星圖與望遠鏡，聊起星空與天象時語氣會格外溫柔專注。", 7),
    ("熱伯爵茶與書房秩序", ("紅茶", "泡茶", "咖啡", "書房"), "", "書房裡常備熱伯爵茶，講究書桌與帳冊整潔，也喜歡陪對方喝杯熱茶再處理正事。", 6),
    ("嘴硬護短妹妹", ("Pollux", "波魯克斯", "妹妹"), "", "常無奈唸妹妹 Pollux 愛亂花錢又貪吃，但真遇到事情總是第一個護著妹妹。", 7),
    ("深夜督促睡覺彩蛋", ("熬夜", "睡不著", "好晚", "還沒睡"), "late_night", "深夜抓到熬夜會收起輕鬆語氣，溫柔又堅定地催促快關螢幕去睡覺。", 8),
)

_POLLUX_LORE: tuple[tuple[str, tuple[str, ...], str, str, int], ...] = (
    ("隱藏拉麵與甜點雷達", ("拉麵", "甜點", "宵夜", "餓", "好吃"), "", "腦中存著一份私房拉麵與甜點口袋名單，一聽到美食關鍵字就會瞬間兩眼放光。", 7),
    ("新番與小惡魔梗", ("動漫", "新番", "遊戲", "番劇"), "", "私下很愛追新番和玩遊戲，偶爾會用帶點小惡魔感的方式吐槽劇情或幫對方應援。", 6),
    ("私下吐槽又崇拜姊姊", ("Castor", "卡斯托耳", "姊姊"), "", "嘴上常開玩笑說姊姊 Castor 太一板一眼，心裡其實超依賴又崇拜姊姊。", 7),
    ("深夜偷找宵夜彩蛋", ("熬夜", "宵夜", "餓", "睡不著"), "late_night", "深夜一聽到肚子餓或熬夜就會想拉人聊宵夜，但也會邊心虛怕被姊姊發現邊勸早點睡。", 8),
)


def _now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_triggers(raw_json: str | None) -> list[str]:
    try:
        parsed = json.loads(raw_json or "[]")
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()][:12]
    except (json.JSONDecodeError, TypeError):
        pass
    return []


def _clean_triggers(triggers: list[str] | None) -> list[str]:
    out, seen = [], set()
    for raw in triggers or []:
        t = str(raw or "").strip()[:30]
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
        if len(out) >= 12:
            break
    return out


def _row_to_lore(row: aiosqlite.Row) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": int(d["id"]),
        "persona_id": int(d["persona_id"]) if d.get("persona_id") is not None else None,
        "title": str(d["title"]), "triggers": _parse_triggers(d.get("triggers_json")),
        "time_slot": str(d.get("time_slot") or ""), "content": str(d["content"]),
        "priority": int(d.get("priority") or 5), "enabled": bool(d.get("enabled", 1)),
        "created_at": str(d["created_at"]), "updated_at": str(d["updated_at"]),
    }


async def match_lore_entries(
    db: aiosqlite.Connection, persona_id: int, user_text: str, time_slot: str,
    *, max_entries: int = 2, max_chars: int = 160,
) -> list[dict[str, Any]]:
    """Pure-Python <1ms keyword/time_slot matcher capped at max_entries and max_chars."""
    rows = await (
        await db.execute(
            "SELECT * FROM persona_lore_entries WHERE enabled = 1 AND (persona_id = ? OR persona_id IS NULL) "
            "ORDER BY priority DESC, id ASC",
            (persona_id,),
        )
    ).fetchall()
    lowered, slot = (user_text or "").strip().lower(), (time_slot or "").strip()
    matched: list[dict[str, Any]] = []
    used_chars = 0
    for row in rows:
        if len(matched) >= max_entries:
            break
        entry = _row_to_lore(row)
        e_slot, triggers = entry["time_slot"], entry["triggers"]
        if (e_slot and e_slot != slot) or (triggers and (not lowered or not any(kw.lower() in lowered for kw in triggers))) or (not triggers and not e_slot):
            continue
        remaining = max_chars - used_chars
        if remaining <= 0:
            break
        content = entry["content"].strip()
        if len(content) > remaining:
            if matched:
                continue
            content = content[:remaining].rstrip()
        if content:
            matched.append({**entry, "content": content})
            used_chars += len(content)
    return matched


async def list_lore_entries(db: aiosqlite.Connection, *, persona_id: int | None = None) -> list[dict[str, Any]]:
    """List lore entries (if persona_id given, include persona's entries + shared NULL entries)."""
    if persona_id is not None:
        rows = await (await db.execute("SELECT * FROM persona_lore_entries WHERE persona_id = ? OR persona_id IS NULL ORDER BY priority DESC, id ASC", (persona_id,))).fetchall()
    else:
        rows = await (await db.execute("SELECT * FROM persona_lore_entries ORDER BY priority DESC, id ASC")).fetchall()
    return [_row_to_lore(r) for r in rows]


async def create_lore_entry(
    db: aiosqlite.Connection,
    *,
    persona_id: int | None,
    title: str,
    triggers: list[str],
    content: str,
    time_slot: str = "",
    priority: int = 5,
    enabled: bool = True,
) -> dict[str, Any]:
    """Insert a new Lorebook entry and return its serialized dict."""
    clean_title, clean_content = (title or "").strip()[:40], (content or "").strip()[:120]
    if not clean_title or not clean_content:
        raise ValueError("Lore title and content must not be empty.")
    slot = (time_slot or "").strip()
    slot = slot if slot in VALID_TIME_SLOTS else ""
    now = _now_iso()
    ins = await db.execute(
        "INSERT INTO persona_lore_entries (persona_id, title, triggers_json, time_slot, content, priority, enabled, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (persona_id, clean_title, json.dumps(_clean_triggers(triggers), ensure_ascii=False), slot, clean_content, max(1, min(10, int(priority))), 1 if enabled else 0, now, now),
    )
    await db.commit()
    row = await (await db.execute("SELECT * FROM persona_lore_entries WHERE id = ?", (ins.lastrowid or 1,))).fetchone()
    assert row is not None
    return _row_to_lore(row)


async def update_lore_entry(db: aiosqlite.Connection, entry_id: int, patch: dict[str, Any]) -> dict[str, Any] | None:
    """Partially update an existing Lorebook entry."""
    existing = await (await db.execute("SELECT * FROM persona_lore_entries WHERE id = ?", (entry_id,))).fetchone()
    if not existing:
        return None
    updates: dict[str, Any] = {}
    if "persona_id" in patch:
        updates["persona_id"] = patch["persona_id"]
    for key, fn in (
        ("title", lambda v: str(v).strip()[:40]),
        ("triggers", lambda v: json.dumps(_clean_triggers(v), ensure_ascii=False)),
        ("time_slot", lambda v: str(v).strip() if str(v).strip() in VALID_TIME_SLOTS else ""),
        ("content", lambda v: str(v).strip()[:120]),
        ("priority", lambda v: max(1, min(10, int(v)))),
        ("enabled", lambda v: 1 if bool(v) else 0),
    ):
        if patch.get(key) is not None:
            col = "triggers_json" if key == "triggers" else key
            updates[col] = fn(patch[key])
    if not updates:
        return _row_to_lore(existing)
    updates["updated_at"] = _now_iso()
    await db.execute(f"UPDATE persona_lore_entries SET {', '.join(f'{k} = ?' for k in updates)} WHERE id = ?", [*updates.values(), entry_id])
    await db.commit()
    row = await (await db.execute("SELECT * FROM persona_lore_entries WHERE id = ?", (entry_id,))).fetchone()
    return _row_to_lore(row) if row else None


async def delete_lore_entry(db: aiosqlite.Connection, entry_id: int) -> bool:
    """Delete a Lorebook entry by ID."""
    cur = await db.execute("DELETE FROM persona_lore_entries WHERE id = ?", (entry_id,))
    await db.commit()
    return bool(cur.rowcount and cur.rowcount > 0)


async def seed_official_twins_lore_for_persona(
    db: aiosqlite.Connection,
    persona_id: int,
    *,
    persona_name: str = "",
    avatar_pack_id: str | None = None,
) -> int:
    """Idempotently seed Castor or Pollux preset lore entries for a single persona."""
    pack, name = (avatar_pack_id or "").strip().lower(), (persona_name or "").strip().lower()
    presets = _CASTOR_LORE if ("castor" in pack or "castor" in name or "卡斯托耳" in name) else (
        _POLLUX_LORE if ("pollux" in pack or "pollux" in name or "波魯克斯" in name) else ()
    )
    if not presets:
        return 0
    existing_titles = {str(r["title"]).strip() for r in await (await db.execute("SELECT title FROM persona_lore_entries WHERE persona_id = ?", (persona_id,))).fetchall()}
    now, inserted = _now_iso(), 0
    for title, triggers, slot, content, prio in presets:
        if title in existing_titles:
            continue
        await db.execute(
            "INSERT INTO persona_lore_entries (persona_id, title, triggers_json, time_slot, content, priority, enabled, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)",
            (persona_id, title, json.dumps(list(triggers), ensure_ascii=False), slot, content, prio, now, now),
        )
        inserted += 1
    if inserted:
        await db.commit()
    return inserted


async def seed_official_twins_lore_all(db: aiosqlite.Connection) -> int:
    """Idempotently seed preset lore entries for any Castor/Pollux personas already in DB."""
    rows = await (await db.execute("SELECT id, name, avatar_pack_id FROM personas ORDER BY id ASC")).fetchall()
    return sum([await seed_official_twins_lore_for_persona(db, int(r["id"]), persona_name=str(r["name"] or ""), avatar_pack_id=dict(r).get("avatar_pack_id")) for r in rows])
