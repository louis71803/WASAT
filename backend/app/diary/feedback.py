"""Standalone margin feedback generator for personal diary entries (strictly preserves original text)."""

import logging
from datetime import UTC, datetime

import aiosqlite
from app.llm import factory as llm_factory
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_provider, get_llm_client_for_role

logger = logging.getLogger("diary.feedback")

_FALLBACK_PERSONA = "You are a warm, attentive personal companion with natural humor."


async def generate_diary_feedback(
    db: aiosqlite.Connection,
    entry_id: int,
) -> str | None:
    """Generate 2-4 sentences of in-character margin feedback without altering diary title/content."""
    entry_row = await (
        await db.execute(
            "SELECT id, entry_date, title, mood, content FROM diary_entries WHERE id = ?",
            (entry_id,),
        )
    ).fetchone()
    if not entry_row:
        return None

    persona_row = await (
        await db.execute("SELECT content_md FROM personas WHERE is_active = 1 LIMIT 1")
    ).fetchone()
    raw_persona = str(persona_row["content_md"]) if persona_row else _FALLBACK_PERSONA

    cfg_rows = await (
        await db.execute(
            "SELECT key, value FROM app_settings WHERE key IN ('user_name', 'bot_name')"
        )
    ).fetchall()
    cfg = {str(r["key"]): str(r["value"]) for r in cfg_rows}
    user_name = cfg.get("user_name") or "Master"
    bot_name = cfg.get("bot_name") or "W.A.S.A.T."

    persona_md = raw_persona.replace("{{USER_NAME}}", user_name).replace("{{BOT_NAME}}", bot_name)

    fact_rows = await (
        await db.execute(
            """
            SELECT category, fact_key, fact_value
            FROM user_profile_facts
            WHERE status = 'active'
            ORDER BY updated_at DESC
            LIMIT 15
            """
        )
    ).fetchall()
    l1_summary = "\n".join(
        f"- [{r['category']}] {r['fact_key']}: {r['fact_value']}" for r in fact_rows
    )

    system_prompt = (
        f"{persona_md.strip()}\n\n"
        "## Task: Diary Margin Feedback\n"
        "- 你正在閱讀使用者的個人日記，請以「頁邊手寫批註」的口吻給予 2 到 4 句有溫度的回應"
        "（共鳴、鼓勵，或符合人設的適度幽默／微傲嬌吐槽）。\n"
        "- 嚴禁改寫、複誦或總結整篇日記原文，也不要說教或情緒勒索。\n"
        "- 配合日記語言回覆，只輸出批註正文。"
    )
    if l1_summary:
        system_prompt += f"\n\n## Known User Profile\n{l1_summary}"

    title = str(entry_row["title"] or "").strip() or "（無標題）"
    user_prompt = (
        f"日期：{entry_row['entry_date']}\n"
        f"心情：{entry_row['mood']}\n"
        f"標題：{title}\n"
        f"日記內容：\n{entry_row['content']}"
    )

    try:
        llm = (
            await get_llm_client_for_provider(db, None)
            if get_llm_client_for_provider is not llm_factory.get_llm_client_for_provider
            else await get_llm_client_for_role(db, "worker")
        )
        resp = await llm.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            tools=None,
            temperature=0.75,
        )
    except (LLMConfigurationError, OSError, RuntimeError, ValueError, TimeoutError) as exc:
        logger.warning("Diary feedback generation degraded gracefully for entry %s: %s", entry_id, exc)
        return None

    feedback = (resp.content or "").strip()
    if not feedback:
        return None

    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    await db.execute(
        "UPDATE diary_entries SET agent_feedback = ?, feedback_updated_at = ? WHERE id = ?",
        (feedback, now_iso, entry_id),
    )
    await db.commit()
    return feedback
