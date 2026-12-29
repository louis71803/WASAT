"""Shared dependency-free L1 cross-persona hygiene: detect & losslessly relocate persona-specific gags."""

from __future__ import annotations

import re
from typing import Any

import aiosqlite

_EXPLICIT_ROLEPLAY_KEY_TOKENS: tuple[str, ...] = (
    "roleplay", "cosplay", "in_character", "character_gag", "persona_gag", "persona_banter", "rp_",
)
_INTERACTION_CUES: tuple[str, ...] = (
    "互動", "梗", "撒嬌", "背", "稱呼", "口癖", "語氣", "語調", "捉弄", "吐槽",
    "扮演", "爆裂魔法", "小惡魔", "默契", "自稱", "拌嘴", "傲嬌", "賣萌", "陪玩",
    "banter", "tone", "style", "gag", "nickname", "tease", "catchphrase", "rp",
    "roleplay", "in_character", "persona",
)
_BILINGUAL_ALIAS_GROUPS: tuple[tuple[str, ...], ...] = (
    ("惠惠", "megumin"),
    ("卡斯托耳", "castor"),
    ("波魯克斯", "pollux"),
)
_PAREN_SPLIT_RE = re.compile(r"[()（）\[\]【】/\s]+")


def _extract_tokens_for_persona(name: str, avatar_pack_id: str | None) -> list[str]:
    tokens: set[str] = set()
    clean_name = name.strip().lower()
    if len(clean_name) >= 2:
        tokens.add(clean_name)
    for part in _PAREN_SPLIT_RE.split(clean_name):
        part = part.strip()
        if len(part) >= 2:
            tokens.add(part)

    raw_pack = (avatar_pack_id or "").strip().lower()
    if raw_pack:
        tail = raw_pack.split("/")[-1].removesuffix(".iki")
        if len(tail) >= 2:
            tokens.add(tail)
        for seg in tail.split("_"):
            if len(seg) >= 3 and seg not in ("final", "model", "avatar", "official", "custom"):
                tokens.add(seg)

    expanded = set(tokens)
    for group in _BILINGUAL_ALIAS_GROUPS:
        if any(alias in tokens or any(alias in t for t in tokens) for alias in group):
            expanded.update(group)
    return sorted(expanded, key=len, reverse=True)


async def collect_persona_tokens(db: aiosqlite.Connection) -> list[dict[str, Any]]:
    """Load existing personas with normalized identifying tokens for cross-persona hygiene."""
    try:
        rows = await (await db.execute("SELECT id, name, avatar_pack_id FROM personas ORDER BY id ASC")).fetchall()
    except aiosqlite.OperationalError:
        return []
    result: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        name = str(d.get("name") or "")
        pack_id = d.get("avatar_pack_id")
        result.append({
            "id": int(d["id"]),
            "name": name,
            "avatar_pack_id": pack_id,
            "tokens": _extract_tokens_for_persona(name, str(pack_id) if pack_id else None),
        })
    return result


def _match_persona_id(text: str, personas: list[dict[str, Any]]) -> int | None:
    lowered = text.lower()
    for p in personas:
        for tok in p.get("tokens", ()):
            if tok and tok in lowered:
                return int(p["id"])
    return None


def detect_persona_specific_l1_fact(
    fact_key: str,
    fact_value: str,
    personas: list[dict[str, Any]],
    *,
    category: str = "",
) -> tuple[bool, int | None]:
    """Return (is_persona_specific, matched_persona_id) with strict anti-false-positive rules."""
    key_lower = (fact_key or "").strip().lower()
    val_lower = (fact_value or "").strip().lower()
    if not key_lower:
        return False, None

    if any(tok in key_lower for tok in _EXPLICIT_ROLEPLAY_KEY_TOKENS) or key_lower.endswith("_rp"):
        return True, _match_persona_id(key_lower, personas) or _match_persona_id(val_lower, personas)

    if (category or "").strip().lower() == "finance":
        return False, None
    key_pid = _match_persona_id(key_lower, personas)
    if key_pid is not None and any(cue in f"{key_lower} {val_lower}" for cue in _INTERACTION_CUES):
        return True, key_pid
    return False, None


async def relocate_persona_specific_l1_facts(db: aiosqlite.Connection) -> dict[str, Any]:
    """Losslessly relocate persona-specific active L1 facts to Layer-B policies and mark L1 superseded."""
    personas = await collect_persona_tokens(db)
    rows = await (
        await db.execute(
            "SELECT id, category, fact_key, fact_value, source, confidence, updated_at "
            "FROM user_profile_facts WHERE status = 'active' ORDER BY id ASC"
        )
    ).fetchall()

    relocated_count = 0
    superseded_ids: list[int] = []
    for row in rows:
        fid = int(row["id"])
        fkey, fval = str(row["fact_key"] or ""), str(row["fact_value"] or "")
        is_specific, matched_pid = detect_persona_specific_l1_fact(
            fkey, fval, personas, category=str(row["category"] or "")
        )
        if not is_specific:
            continue
        if matched_pid is not None:
            src = str(row["source"] or "user_explicit")
            conf = float(row["confidence"]) if row["confidence"] is not None else 0.9
            cur = await db.execute(
                "INSERT OR IGNORE INTO relationship_policies "
                "(persona_id, policy_key, category, instruction, source, confidence, active, updated_at) "
                "VALUES (?, ?, 'banter', ?, ?, ?, 1, COALESCE(NULLIF(?, ''), datetime('now')))",
                (matched_pid, fkey[:120], fval[:200], src, conf, str(row["updated_at"] or "")),
            )
            if cur.rowcount and cur.rowcount > 0:
                relocated_count += 1
        await db.execute(
            "UPDATE user_profile_facts SET status = 'superseded', updated_at = datetime('now') WHERE id = ?",
            (fid,),
        )
        superseded_ids.append(fid)

    if superseded_ids or relocated_count:
        await db.commit()
    return {"relocated_count": relocated_count, "superseded_ids": superseded_ids}
