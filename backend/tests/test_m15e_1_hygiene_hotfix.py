"""Regression tests for M15E.1: L1 cross-persona hygiene, lossless relocation, and write guards."""

from __future__ import annotations

import pytest
from app.agent.memory import format_l1_profile_markdown, list_profile_facts
from app.agent.persona import build_system_prompt
from app.agent.profile_tools import execute_save_user_preference
from app.core.database import get_db_connection, init_db
from app.core.migrations import run_migrations
from app.memory_consolidation.cleanup import run_safe_memory_cleanup
from app.memory_consolidation.schemas import ConsolidationCleanupRequest
from app.memory_consolidation.store import apply_inferred_facts


async def _seed_three_personas() -> tuple[int, int, int]:
    await init_db()
    async with get_db_connection() as db:
        await db.execute("DELETE FROM personas")
        c1 = await db.execute(
            "INSERT INTO personas (name, content_md, is_active, avatar_pack_id, updated_at) "
            "VALUES ('惠惠', '# Megumin', 1, 'custom/megumin_final', datetime('now'))"
        )
        c2 = await db.execute(
            "INSERT INTO personas (name, content_md, is_active, avatar_pack_id, updated_at) "
            "VALUES ('Castor（卡斯托耳）', '# Castor', 0, 'official/castor', datetime('now'))"
        )
        c3 = await db.execute(
            "INSERT INTO personas (name, content_md, is_active, avatar_pack_id, updated_at) "
            "VALUES ('Pollux（波魯克斯）', '# Pollux', 0, 'official/pollux', datetime('now'))"
        )
        await db.commit()
        return int(c1.lastrowid or 1), int(c2.lastrowid or 2), int(c3.lastrowid or 3)


@pytest.mark.asyncio
async def test_legacy_db_migration_losslessly_relocates_persona_roleplay_fact() -> None:
    """run_migrations moves legacy megumin_roleplay to Megumin's Layer-B policies without harming normal L1 facts."""
    megumin_id, castor_id, pollux_id = await _seed_three_personas()

    async with get_db_connection() as db:
        await db.executemany(
            """
            INSERT INTO user_profile_facts (category, fact_key, fact_value, source, status, confidence, updated_at)
            VALUES (?, ?, ?, 'user_explicit', 'active', 1.0, datetime('now'))
            """,
            [
                ("preference", "megumin_roleplay", "喜歡爆裂魔法與背妳回家的互動梗"),
                ("finance", "protein_drink_needs_tag", "買高蛋白飲品要加健身標籤"),
                ("finance", "transaction_naming_convention", "餐飲品項需含店名"),
            ],
        )
        await db.commit()

        await run_migrations(db)

        # 1) Legacy roleplay fact is superseded (not hard-deleted) and excluded from active L1
        rp_row = await (
            await db.execute("SELECT status FROM user_profile_facts WHERE fact_key = 'megumin_roleplay'")
        ).fetchone()
        assert rp_row is not None and rp_row["status"] == "superseded"

        active_keys = {f.fact_key for f in await list_profile_facts(db)}
        assert "megumin_roleplay" not in active_keys
        assert {"protein_drink_needs_tag", "transaction_naming_convention"}.issubset(active_keys)

        l1_md = await format_l1_profile_markdown(db)
        assert "megumin_roleplay" not in l1_md
        assert "protein_drink_needs_tag" in l1_md
        assert "transaction_naming_convention" in l1_md

        # 2) Losslessly relocated to Megumin's Layer-B relationship_policies
        pol_rows = await (
            await db.execute(
                "SELECT persona_id, policy_key, category, instruction, active "
                "FROM relationship_policies WHERE policy_key = 'megumin_roleplay'"
            )
        ).fetchall()
        assert len(pol_rows) == 1
        assert int(pol_rows[0]["persona_id"]) == megumin_id
        assert pol_rows[0]["category"] == "banter"
        assert "爆裂魔法" in str(pol_rows[0]["instruction"])
        assert int(pol_rows[0]["active"]) == 1

        # 3) Switching to Castor or Pollux produces zero bleed in System Prompt; Megumin keeps it
        castor_prompt = await build_system_prompt(
            db, l1_profile_block=l1_md, persona_id=castor_id, include_firefly_context=False
        )
        pollux_prompt = await build_system_prompt(
            db, l1_profile_block=l1_md, persona_id=pollux_id, include_firefly_context=False
        )
        megumin_prompt = await build_system_prompt(
            db, l1_profile_block=l1_md, persona_id=megumin_id, include_firefly_context=False
        )
        assert "megumin_roleplay" not in castor_prompt and "爆裂魔法" not in castor_prompt
        assert "megumin_roleplay" not in pollux_prompt and "爆裂魔法" not in pollux_prompt
        assert "爆裂魔法" in megumin_prompt

        # 4) Re-running run_migrations is strictly idempotent
        await run_migrations(db)
        pol_cnt = await (
            await db.execute("SELECT COUNT(*) AS cnt FROM relationship_policies WHERE policy_key = 'megumin_roleplay'")
        ).fetchone()
        assert pol_cnt is not None and int(pol_cnt["cnt"]) == 1


@pytest.mark.asyncio
async def test_dreamer_apply_inferred_facts_blocks_persona_gags() -> None:
    """Layer-A apply_inferred_facts drops persona-specific roleplay/banter candidates while keeping real facts."""
    await _seed_three_personas()

    async with get_db_connection() as db:
        written = await apply_inferred_facts(
            db,
            [
                {"category": "preference", "fact_key": "megumin_roleplay", "fact_value": "喜歡一起唸爆裂魔法中二台詞"},
                {"category": "preference", "fact_key": "castor_banter", "fact_value": "喜歡姊姊冷幽默吐槽互動梗"},
                {"category": "preference", "fact_key": "favorite_tea", "fact_value": "平時最喜歡喝無糖烏龍茶"},
            ],
        )
        assert written == 1
        active_keys = {f.fact_key for f in await list_profile_facts(db)}
        assert "favorite_tea" in active_keys
        assert "megumin_roleplay" not in active_keys
        assert "castor_banter" not in active_keys


@pytest.mark.asyncio
async def test_save_user_preference_tool_redirects_roleplay_and_cleanup_rechecks() -> None:
    """execute_save_user_preference redirects roleplay gags to relationship_policies without polluting L1."""
    _, _, pollux_id = await _seed_three_personas()

    async with get_db_connection() as db:
        res = await execute_save_user_preference(
            db,
            {
                "category": "preference",
                "fact_key": "pollux_roleplay",
                "fact_value": "喜歡看她耍小惡魔捉弄互動",
            },
        )
        assert res["status"] == "redirected_to_persona_policy"
        assert res["persona_id"] == pollux_id

        active_keys = {f.fact_key for f in await list_profile_facts(db)}
        assert "pollux_roleplay" not in active_keys

        pol = await (
            await db.execute(
                "SELECT persona_id, instruction FROM relationship_policies WHERE policy_key = 'pollux_roleplay'"
            )
        ).fetchone()
        assert pol is not None and int(pol["persona_id"]) == pollux_id
        assert "小惡魔" in str(pol["instruction"])

        # Normal finance rule mentioning a character name for merch budget is NOT falsely blocked
        fin_res = await execute_save_user_preference(
            db,
            {
                "category": "finance",
                "fact_key": "castor_merch_budget",
                "fact_value": "每月動漫周邊預算上限 1000 元",
            },
        )
        assert fin_res["status"] == "saved"

        # Deterministic cleanup also relocates any directly-inserted persona gag in L1
        await db.execute(
            "INSERT INTO user_profile_facts (category, fact_key, fact_value, source, status, updated_at) "
            "VALUES ('preference', 'pollux_character_gag', '被捉弄時會笑出來', 'auto_inferred', 'active', datetime('now'))"
        )
        await db.commit()
        clean_res = await run_safe_memory_cleanup(
            db,
            ConsolidationCleanupRequest(
                persona_id=pollux_id,
                remove_paused_auto_policies=False,
                remove_auto_digests=False,
                semantic_dedupe_with_llm=False,
            ),
        )
        assert clean_res.facts_superseded >= 1
        assert "pollux_character_gag" not in {f.fact_key for f in await list_profile_facts(db)}
