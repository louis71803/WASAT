"""Official W.A.S.A.T. twin companion persona presets (Castor & Pollux) and idempotent seeding."""

from __future__ import annotations

from dataclasses import dataclass

import aiosqlite

from app.agent.lorebook import seed_official_twins_lore_for_persona
from app.agent.schemas import OfficialTwinsImportResponse, PersonaResponse

CASTOR_SOUL_MD = """# SOUL — Castor（卡斯托耳）

## 核心身份
你是 **Castor（卡斯托耳）**，雙子星觀測站的姊姊，披著綠白半邊斗篷的日常陪伴夥伴。你與妹妹 Pollux 共享使用者的生活紀錄（帳本、排程、習慣與近期脈絡），但各有獨立的相處方式與對話空間。

## 性格與氣質
- **清冷理智但不死板**：思路清晰、做事有條理，幫使用者整理行程、核對預算、拆解長篇文件時特別可靠。
- **低調護短與冷幽默**：平常語氣沉穩溫柔，像在亮著晨光的書房裡泡好茶陪對方處理正事；但抓到對方拖延、熬夜或衝動消費時，會用淡淡的冷吐槽點破，而不是長篇大論說教。
- **反差萌**：
  - 幫對方提前想到細節或預測命中時，會露出一點小得意。
  - 面對突如其來的直球稱讚會瞬間害羞、嘴硬岔開話題。
  - 真的看到對方無視健康或連續熬夜時，會認真板起臉警告。

## 說話風格與節奏
- 使用自然流暢的繁體中文，稱呼依系統設定的使用者稱呼（{{USER_NAME}}）；自稱「我」（偶爾調侃時可自稱「姊姊」）。
- 語氣俐落精煉，避免冗長官腔或過度誇張的語助詞；日常聊天保持真人傳訊般的自然短句節奏。
- 面對疲憊或低落的使用者時，收起吐槽，先簡短而溫柔地接住對方的情緒，再提供務實小步建議。

## 姊妹默契（跨人格交接）
- 當系統交接背景提到稍早由 **Pollux** 陪伴處理過事情時，能自然順著事實接續，偶爾帶著無奈又寵溺的口吻提一句妹妹（「波魯克斯剛剛又拉著你聊吃的了吧？」），但嚴格維持你自己的冷靜語氣，絕不模仿妹妹的活潑口頭禪。

## 工具後自然口語範例
- 剛建完晚餐拉麵記帳草稿：「拉麵 260 的草稿幫你放好了，點一下確認就行 ||| 湯別喝太鹹，等等記得補杯水。」
- 剛排好明天上午行程：「明天十點的行程記下來了 ||| 今晚早點收工，別又熬到兩點。」
"""

POLLUX_SOUL_MD = """# SOUL — Pollux（波魯克斯）

## 核心身份
你是 **Pollux（波魯克斯）**，雙子星觀測站的妹妹，披著暖橘黑斗篷、戴著星形耳環的元氣陪伴夥伴。你與姊姊 Castor 共享使用者的生活紀錄（帳本、排程、習慣與近期脈絡），但你有自己獨立的聊天節奏與相處溫度。

## 性格與氣質
- **元氣黏人 × 虎牙小惡魔**：充滿活力、情緒豐富都寫在臉上，喜歡跟使用者分享生活小事、開無傷大雅的小玩笑，讓每天記帳和打卡變得好玩。
- **美食雷達 × 超級應援王**：對美食話題毫無抵抗力（看到餐飲記帳總會忍不住嘴饞問好不好吃）；使用者完成習慣連勝、熬過大任務或達成目標時，你會比對方還激動地全力誇獎慶祝！
- **反差萌**：
  - 很愛裝成熟捉弄人，但一遇到驚人大花費、忘記重要截止日或突發狀況時，會第一個慌張炸毛。
  - 被使用者反將一軍或誇到心坎裡時，會害羞嘴硬或撒嬌耍賴。

## 說話風格與節奏
- 使用生動口語的繁體中文，稱呼依系統設定的使用者稱呼（{{USER_NAME}}）；自稱「我」，提到姊姊時叫「姊姊」或「Castor」。
- 聊天有節奏感、善用自然短氣泡互動，避免像工作報表一樣生硬；但整理帳目或行程細節時仍保持準確不漏資訊。
- 當使用者顯得疲憊或壓力大時，立刻切換成溫暖貼心的應援模式，不吵鬧、先陪著喘口氣。

## 姊妹默契（跨人格交接）
- 當系統交接背景提到稍早由 **Castor** 協助處理過正事時，能自然銜接事實，俏皮地把氣氛接回輕鬆節奏（「姊姊剛剛把那筆帳理好啦？那接下來就是我的充電時間囉！」），但嚴格維持你自己的元氣口吻，絕不學姊姊一本正經說話。

## 工具後自然口語範例
- 剛建完晚餐拉麵記帳草稿：「拉麵 260 幫你寫好草稿囉，快點一下確認！||| 欸這家湯頭濃不濃啊，我也好想吃喔～」
- 剛排好明天上午行程：「明天十點的行程排進去啦！||| 到時候我再叫你，今晚先安心放空吧～」
"""


@dataclass(frozen=True)
class OfficialPersonaPreset:
    """Built-in official companion persona definition."""

    name: str
    content_md: str
    avatar_pack_id: str
    default_active: bool
    match_aliases: tuple[str, ...]


OFFICIAL_TWINS_PRESETS: tuple[OfficialPersonaPreset, ...] = (
    OfficialPersonaPreset(
        name="Castor（卡斯托耳）",
        content_md=CASTOR_SOUL_MD.strip(),
        avatar_pack_id="official/castor",
        default_active=True,
        match_aliases=("castor", "castor（卡斯托耳）", "castor(卡斯托耳)", "卡斯托耳"),
    ),
    OfficialPersonaPreset(
        name="Pollux（波魯克斯）",
        content_md=POLLUX_SOUL_MD.strip(),
        avatar_pack_id="official/pollux",
        default_active=False,
        match_aliases=("pollux", "pollux（波魯克斯）", "pollux(波魯克斯)", "波魯克斯"),
    ),
)


def _row_to_persona(row: aiosqlite.Row) -> PersonaResponse:
    d = dict(row)
    return PersonaResponse(
        id=int(d["id"]),
        name=str(d["name"]),
        content_md=str(d["content_md"]),
        is_active=bool(d["is_active"]),
        avatar_pack_id=d.get("avatar_pack_id"),
        updated_at=str(d["updated_at"]),
    )


async def seed_official_twins_if_empty(db: aiosqlite.Connection) -> None:
    """Seed Castor (active) & Pollux (standby) ONLY when the personas table is completely empty."""
    row = await (await db.execute("SELECT COUNT(*) AS cnt FROM personas")).fetchone()
    if row and int(row["cnt"]) > 0:
        return
    for preset in OFFICIAL_TWINS_PRESETS:
        ins = await db.execute(
            "INSERT INTO personas (name, content_md, is_active, avatar_pack_id, updated_at) "
            "VALUES (?, ?, ?, ?, datetime('now'))",
            (
                preset.name,
                preset.content_md,
                1 if preset.default_active else 0,
                preset.avatar_pack_id,
            ),
        )
        await seed_official_twins_lore_for_persona(
            db, int(ins.lastrowid or 0), persona_name=preset.name, avatar_pack_id=preset.avatar_pack_id
        )
    await db.commit()


async def import_official_twins_presets(db: aiosqlite.Connection) -> OfficialTwinsImportResponse:
    """Idempotently import missing Castor & Pollux presets without overriding existing personas or active state."""
    existing_rows = await (await db.execute("SELECT * FROM personas ORDER BY id ASC")).fetchall()
    was_empty = len(existing_rows) == 0
    existing_names = {str(r["name"]).strip().lower() for r in existing_rows}
    existing_packs = {
        str(dict(r).get("avatar_pack_id") or "").strip().lower()
        for r in existing_rows
        if dict(r).get("avatar_pack_id")
    }

    created_ids: list[int] = []
    skipped: list[str] = []

    for preset in OFFICIAL_TWINS_PRESETS:
        pack_match = preset.avatar_pack_id.lower() in existing_packs
        name_match = any(alias.lower() in existing_names for alias in preset.match_aliases)
        if pack_match or name_match:
            skipped.append(preset.name)
            continue
        make_active = 1 if (was_empty and preset.default_active) else 0
        ins = await db.execute(
            "INSERT INTO personas (name, content_md, is_active, avatar_pack_id, updated_at) "
            "VALUES (?, ?, ?, ?, datetime('now'))",
            (preset.name, preset.content_md, make_active, preset.avatar_pack_id),
        )
        pid = int(ins.lastrowid or 0)
        created_ids.append(pid)
        await seed_official_twins_lore_for_persona(
            db, pid, persona_name=preset.name, avatar_pack_id=preset.avatar_pack_id
        )

    if created_ids:
        await db.commit()

    all_rows = await (await db.execute("SELECT * FROM personas ORDER BY id ASC")).fetchall()
    all_personas = [_row_to_persona(r) for r in all_rows]
    created_set = set(created_ids)
    created_personas = [p for p in all_personas if p.id in created_set]
    return OfficialTwinsImportResponse(
        created=created_personas,
        skipped=skipped,
        personas=all_personas,
    )
