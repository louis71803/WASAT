"""Regression tests for M15H-3.1 unified persona placeholder rendering across all backend modules."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from app.agent.persona import build_system_prompt, create_persona
from app.agent.schemas import PersonaCreateRequest
from app.core.database import get_db_connection, init_db
from app.core.persona_vars import load_persona_var_values, render_persona_placeholders
from app.diary.feedback import generate_diary_feedback
from app.diary.schemas import DiaryEntryCreate
from app.diary.service import create_diary_entry
from app.llm.base import LLMResponse
from app.llm.factory import set_llm_client_override
from app.memory_consolidation.context_loader import load_persona_policy_snapshot
from app.proactive.prompt_builder import assemble_reminder_prompt
from app.reports.annual_schemas import AnnualAnswerEntry
from app.reports.annual_service import (
    generate_annual_review,
    save_annual_answers,
    synthesize_annual_reflections,
)
from app.reports.service import generate_monthly_report


class _CapturingWorkerLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.captured_messages: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: Any = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        self.captured_messages.append(list(messages))
        return LLMResponse(content=self.reply, model="mock-worker")


def test_render_persona_placeholders_variants_and_fallbacks() -> None:
    """Exact and spaced placeholder variants are replaced; empty names fall back safely."""
    raw = "嗨 {{USER_NAME}} 與 {{ USER_NAME }}，我是 {{BOT_NAME}}（{{ BOT_NAME }}）！"
    rendered = render_persona_placeholders(raw, user_name="阿明", bot_name="小星")
    assert rendered == "嗨 阿明 與 阿明，我是 小星（小星）！"

    fallback = render_persona_placeholders(raw, user_name="", bot_name="  ")
    assert "Master" in fallback
    assert "W.A.S.A.T." in fallback
    assert "{{" not in fallback


@pytest.mark.asyncio
async def test_reports_annual_synthesis_monthly_and_background_modules_render_placeholders(
    isolated_test_env: Path,
) -> None:
    """Verify input prompt rendering + output fallback scrubbing across annual, synthesis, monthly, diary, proactive, and dreaming."""
    await init_db(isolated_test_env)
    async with get_db_connection(isolated_test_env) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('user_name', '阿明', 0)"
        )
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES ('assistant_name', '小星', 0)"
        )
        await db.commit()

        u_name, b_name = await load_persona_var_values(db)
        assert (u_name, b_name) == ("阿明", "小星")

        persona = await create_persona(
            db,
            PersonaCreateRequest(
                name="雙子星測試",
                content_md="你是 {{BOT_NAME}}，請溫柔稱呼 {{USER_NAME}}，也可以叫 {{ USER_NAME }} 喔！",
                is_active=True,
            ),
        )

        # 1. Annual review: input prompt rendered + LLM-echoed {{USER_NAME}} scrubbed in companion_letter
        annual_llm = _CapturingWorkerLLM(
            json.dumps(
                {
                    "quarterly_highlights": {"Q1": "起步", "Q2": "", "Q3": "", "Q4": ""},
                    "dimensions": {
                        "work_study": "穩健前進",
                        "health_energy": "規律作息",
                        "relationships": "溫暖連結",
                        "self_investment": "持續學習",
                    },
                    "goals_review": "目標清楚",
                    "recurring_patterns": ["重視睡眠"],
                    "suggested_next_goals": ["每週運動"],
                    "companion_letter": "親愛的 {{USER_NAME}}，我是 {{ BOT_NAME }}，今年你超棒！",
                },
                ensure_ascii=False,
            )
        )
        set_llm_client_override(annual_llm)
        annual = await generate_annual_review(db, 2026, persona_id=persona.id)
        sys_annual = str(annual_llm.captured_messages[0][0]["content"])
        assert "阿明" in sys_annual and "小星" in sys_annual
        assert "{{USER_NAME}}" not in sys_annual and "{{BOT_NAME}}" not in sys_annual
        assert "親愛的 阿明，我是 小星" in annual.companion_letter
        assert "{{" not in annual.companion_letter

        # 2. Annual reflection synthesis: input prompt rendered + output scrubbed
        await save_annual_answers(db, 2026, [AnnualAnswerEntry(question_id="Q01", answer_md="穩健的一年")])
        synth_llm = _CapturingWorkerLLM("給 {{ USER_NAME }} 的提煉：{{BOT_NAME}} 陪你一起前進！")
        set_llm_client_override(synth_llm)
        synthesized = await synthesize_annual_reflections(db, 2026, persona_id=persona.id)
        sys_synth = str(synth_llm.captured_messages[0][0]["content"])
        assert "阿明" in sys_synth and "小星" in sys_synth
        assert "{{USER_NAME}}" not in sys_synth and "{{BOT_NAME}}" not in sys_synth
        assert "給 阿明 的提煉：小星 陪你一起前進！" in synthesized.reflection_synthesis_md
        assert "{{" not in synthesized.reflection_synthesis_md

        # 3. Monthly report: input prompt rendered + output scrubbed
        monthly_llm = _CapturingWorkerLLM("## 月度總結\n嗨 {{USER_NAME}}，{{BOT_NAME}} 幫你整理好了！")
        set_llm_client_override(monthly_llm)
        monthly = await generate_monthly_report(db, "2026-11", push=False, persona_id=persona.id)
        sys_monthly = str(monthly_llm.captured_messages[0][0]["content"])
        assert "阿明" in sys_monthly and "小星" in sys_monthly
        assert "{{USER_NAME}}" not in sys_monthly and "{{BOT_NAME}}" not in sys_monthly
        assert "嗨 阿明，小星 幫你整理好了！" in monthly.summary_md
        assert "{{" not in monthly.summary_md

        # 4. Agent system prompt, diary feedback, proactive prompt, and dreaming policy snapshot
        agent_prompt = await build_system_prompt(db, persona_id=persona.id)
        assert "阿明" in agent_prompt and "小星" in agent_prompt
        assert "{{USER_NAME}}" not in agent_prompt and "{{BOT_NAME}}" not in agent_prompt

        entry = await create_diary_entry(
            db, DiaryEntryCreate(entry_date="2026-11-15", title="散步", mood="calm", content="今天心情很平靜。")
        )
        diary_llm = _CapturingWorkerLLM("真棒的散步時光！")
        set_llm_client_override(diary_llm)
        await generate_diary_feedback(db, entry.id)
        sys_diary = str(diary_llm.captured_messages[0][0]["content"])
        assert "阿明" in sys_diary and "{{USER_NAME}}" not in sys_diary

        from datetime import UTC, datetime

        rem_msgs = await assemble_reminder_prompt(
            db,
            kind="reminder",
            title="開會",
            description="",
            remind_at="2026-11-15T10:00:00",
            now_local=datetime(2026, 11, 15, 10, 0, tzinfo=UTC),
            tz_label="UTC",
            persona_id=persona.id,
        )
        assert "阿明" in str(rem_msgs[0]["content"]) and "{{USER_NAME}}" not in str(rem_msgs[0]["content"])

        _, soul_summary, _ = await load_persona_policy_snapshot(db, persona.id)
        assert "阿明" in soul_summary and "小星" in soul_summary
        assert "{{USER_NAME}}" not in soul_summary and "{{BOT_NAME}}" not in soul_summary
