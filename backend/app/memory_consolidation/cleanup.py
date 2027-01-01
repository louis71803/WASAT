"""One-click safe memory deduplication and cleanup (strictly protecting user_explicit & manual diaries)."""

import logging
from typing import Any

import aiosqlite

from app.agent.persona import resolve_active_persona_id
from app.core.events import MemoryDeleteRequestedEvent, event_bus
from app.core.l1_hygiene import relocate_persona_specific_l1_facts
from app.core.locks import CONSOLIDATION_LOCK
from app.core.persona_vars import render_persona_text
from app.llm import factory as llm_factory
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_provider, get_llm_client_for_role
from app.memory_consolidation.context_loader import safe_truncate
from app.memory_consolidation.prompts import parse_dream_json
from app.memory_consolidation.schemas import (
    ConsolidationCleanupRequest,
    ConsolidationCleanupResponse,
)

logger = logging.getLogger("memory_consolidation.cleanup")

_CLEANUP_SYSTEM_PROMPT = """You are W.A.S.A.T.'s safe memory deduplication auditor.
Given the active SOUL persona, locked `user_explicit` facts/policies, and `auto_inferred` candidate facts/policies, identify ONLY redundant or obsolete `auto_inferred` IDs to clean up.
Return STRICT JSON ONLY:
{
  "supersede_fact_ids": [1, 2],
  "delete_policy_ids": [3, 4]
}
RULES:
1. Mark an `auto_inferred` fact ID in `supersede_fact_ids` ONLY IF it:
   - duplicates an existing `user_explicit` fact or another clearer `auto_inferred` fact (keep the better/newer one), OR
   - is an outdated progress value superseded by a newer progress fact (e.g. older page count), OR
   - is a one-off single-day past event that should not stay in permanent L1.
2. Mark an `auto_inferred` policy ID in `delete_policy_ids` ONLY IF it:
   - repeats base persona tone/catchphrases already defined in SOUL, OR
   - repeats accounting/domain rules already stored in L1 facts, OR
   - is semantically duplicate with a `user_explicit` policy or another kept `auto_inferred` policy.
3. NEVER include any ID that is not in the provided `auto_inferred` lists. If nothing is redundant, return empty arrays [].
"""


async def _run_semantic_dedupe(
    db: aiosqlite.Connection,
    persona_id: int,
) -> tuple[int, int, bool, str]:
    """Ask Worker LLM to identify duplicate auto_inferred facts and target persona's policies."""
    p_row = await (
        await db.execute("SELECT name, content_md FROM personas WHERE id = ?", (persona_id,))
    ).fetchone()
    if p_row:
        rendered_soul = await render_persona_text(
            db, str(p_row["content_md"] or ""), fallback_bot_name=str(p_row["name"] or "")
        )
        soul_text = f"[{p_row['name']}]\n{safe_truncate(rendered_soul, 500)}"
    else:
        soul_text = "None"

    all_facts = await (
        await db.execute(
            "SELECT id, category, fact_key, fact_value, source, updated_at FROM user_profile_facts "
            "WHERE status = 'active' ORDER BY id ASC"
        )
    ).fetchall()
    all_policies = await (
        await db.execute(
            "SELECT id, category, policy_key, instruction, source, active, updated_at FROM relationship_policies "
            "WHERE persona_id = ? AND active = 1 ORDER BY id ASC",
            (persona_id,),
        )
    ).fetchall()

    auto_facts = [r for r in all_facts if str(r["source"] or "") == "auto_inferred"]
    auto_policies = [r for r in all_policies if str(r["source"] or "") == "auto_inferred"]
    if not auto_facts and not auto_policies:
        return 0, 0, False, "無待比對的自動萃取記憶。"

    explicit_facts = [r for r in all_facts if str(r["source"] or "") == "user_explicit"]
    explicit_policies = [r for r in all_policies if str(r["source"] or "") == "user_explicit"]

    user_prompt = (
        f"## Active SOUL\n{soul_text}\n\n"
        "## Locked user_explicit L1 Facts (DO NOT TOUCH)\n"
        + ("\n".join(f"- [{r['category']}] {r['fact_key']}: {safe_truncate(str(r['fact_value']), 140)}" for r in explicit_facts) or "None")
        + "\n\n## Candidate auto_inferred L1 Facts (can supersede by ID)\n"
        + ("\n".join(f"- id={r['id']} [{r['category']}] {r['fact_key']}: {safe_truncate(str(r['fact_value']), 140)} (updated={r['updated_at']})" for r in auto_facts) or "None")
        + "\n\n## Locked user_explicit Policies (DO NOT TOUCH)\n"
        + ("\n".join(f"- [{r['category']}] {r['policy_key']}: {safe_truncate(str(r['instruction']), 140)}" for r in explicit_policies) or "None")
        + "\n\n## Candidate auto_inferred Active Policies (can delete by ID)\n"
        + ("\n".join(f"- id={r['id']} [{r['category']}] {r['policy_key']}: {safe_truncate(str(r['instruction']), 140)} (updated={r['updated_at']})" for r in auto_policies) or "None")
    )

    try:
        llm = (
            await get_llm_client_for_provider(db, None)
            if get_llm_client_for_provider is not llm_factory.get_llm_client_for_provider
            else await get_llm_client_for_role(db, "worker")
        )
        resp = await llm.chat(
            messages=[
                {"role": "system", "content": _CLEANUP_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            tools=None,
            temperature=0.2,
        )
    except (LLMConfigurationError, OSError, RuntimeError, ValueError, TimeoutError) as exc:
        logger.warning("Semantic memory cleanup skipped due to Worker LLM error: %s", exc)
        return 0, 0, False, f"Worker LLM 無法連線，僅完成確定性清理（{str(exc)[:100]}）。"

    parsed = parse_dream_json(resp.content)
    if not isinstance(parsed, dict):
        return 0, 0, True, "Worker LLM 回傳格式無法解析，僅完成確定性清理。"

    allowed_fact_ids = {int(r["id"]) for r in auto_facts}
    allowed_pol_ids = {int(r["id"]) for r in auto_policies}

    raw_fids: list[Any] = parsed.get("supersede_fact_ids") if isinstance(parsed.get("supersede_fact_ids"), list) else []
    raw_pids: list[Any] = parsed.get("delete_policy_ids") if isinstance(parsed.get("delete_policy_ids"), list) else []
    target_fids = [int(i) for i in raw_fids if isinstance(i, int) and i in allowed_fact_ids]
    target_pids = [int(i) for i in raw_pids if isinstance(i, int) and i in allowed_pol_ids]

    superseded_cnt = 0
    if target_fids:
        ph = ",".join("?" for _ in target_fids)
        cur = await db.execute(
            f"UPDATE user_profile_facts SET status = 'superseded', updated_at = datetime('now') "
            f"WHERE id IN ({ph}) AND source = 'auto_inferred' AND status = 'active'",
            target_fids,
        )
        superseded_cnt = int(cur.rowcount or 0)

    deduped_pol_cnt = 0
    if target_pids:
        ph = ",".join("?" for _ in target_pids)
        cur = await db.execute(
            f"DELETE FROM relationship_policies WHERE id IN ({ph}) AND persona_id = ? AND source = 'auto_inferred'",
            [*target_pids, persona_id],
        )
        deduped_pol_cnt = int(cur.rowcount or 0)

    await db.commit()
    return superseded_cnt, deduped_pol_cnt, True, "已完成確定性與語意去重整理。"


async def run_safe_memory_cleanup(
    db: aiosqlite.Connection,
    payload: ConsolidationCleanupRequest,
) -> ConsolidationCleanupResponse:
    """Execute one-click safe cleanup scoped to target persona's policies without touching user_explicit."""
    async with CONSOLIDATION_LOCK:
        target_pid = (
            payload.persona_id if payload.persona_id is not None else await resolve_active_persona_id(db)
        )
        paused_deleted = 0
        if payload.remove_paused_auto_policies:
            cur = await db.execute(
                "DELETE FROM relationship_policies "
                "WHERE persona_id = ? AND active = 0 AND source = 'auto_inferred'",
                (target_pid,),
            )
            paused_deleted = int(cur.rowcount or 0)

        digests_deleted = 0
        deleted_diary_ids: list[int] = []
        if payload.remove_auto_digests:
            d_rows = await (
                await db.execute("SELECT id FROM diary_entries WHERE source = 'auto_digest'")
            ).fetchall()
            deleted_diary_ids = [int(r["id"]) for r in d_rows]
            if deleted_diary_ids:
                ph = ",".join("?" for _ in deleted_diary_ids)
                cur = await db.execute(
                    f"DELETE FROM diary_entries WHERE id IN ({ph}) AND source = 'auto_digest'",
                    deleted_diary_ids,
                )
                digests_deleted = int(cur.rowcount or 0)

        await db.commit()

        for did in deleted_diary_ids:
            await event_bus.publish(MemoryDeleteRequestedEvent(source_type="diary", source_id=did))

        hygiene_res = await relocate_persona_specific_l1_facts(db)
        hygiene_superseded = len(hygiene_res["superseded_ids"])

        facts_superseded = hygiene_superseded
        policies_deduped = 0
        llm_used = False
        note = (
            f"已完成確定性清理，並將 {hygiene_superseded} 筆角色專屬互動搬移至對應夥伴相處策略。"
            if hygiene_superseded > 0
            else "已完成確定性清理（未變更任何手動鎖定記憶與手寫日記）。"
        )
        if payload.semantic_dedupe_with_llm:
            sem_facts, policies_deduped, llm_used, note = await _run_semantic_dedupe(db, target_pid)
            facts_superseded += sem_facts

        return ConsolidationCleanupResponse(
            paused_policies_deleted=paused_deleted,
            auto_digests_deleted=digests_deleted,
            facts_superseded=facts_superseded,
            policies_deduped=policies_deduped,
            llm_used=llm_used,
            note=note,
        )
