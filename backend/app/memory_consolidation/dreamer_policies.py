"""Track-B per-persona relationship policy consolidation sub-loop for L4 dreaming."""

import logging
from collections import defaultdict
from datetime import datetime
from typing import Any

import aiosqlite

from app.agent.persona import resolve_active_persona_id
from app.llm.base import LLMConfigurationError
from app.memory_consolidation.context_loader import load_persona_policy_snapshot
from app.memory_consolidation.policy_store import apply_inferred_policies
from app.memory_consolidation.prompts import (
    POLICY_DREAMER_SYSTEM_PROMPT,
    build_policy_dream_input_prompt,
    parse_dream_json,
)
from app.notifications.service import get_notification_stats

logger = logging.getLogger("memory_consolidation.dreamer_policies")


async def run_layer_b_policy_consolidation(
    db: aiosqlite.Connection,
    llm: Any,
    new_messages: list[dict[str, Any]],
    signals: list[dict[str, Any]],
    ref_utc: datetime,
    *,
    tombstones: set[str],
) -> tuple[int, str | None]:
    """Run focused policy review separately for each persona_id with new chats or signals."""
    if not new_messages and not signals:
        return 0, None

    default_pid = await resolve_active_persona_id(db)
    msgs_by_pid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    sigs_by_pid: dict[int, list[dict[str, Any]]] = defaultdict(list)

    for m in new_messages:
        pid = int(m["persona_id"]) if m.get("persona_id") is not None else default_pid
        msgs_by_pid[pid].append(m)
    for s in signals:
        pid = int(s["persona_id"]) if s.get("persona_id") is not None else default_pid
        sigs_by_pid[pid].append(s)

    active_pids = sorted(set(msgs_by_pid) | set(sigs_by_pid))
    if not active_pids:
        return 0, None

    stats = await get_notification_stats(db, days=7, now_utc=ref_utc)
    total_upserted = 0

    for pid in active_pids:
        persona_name, soul_summary, existing_policies = await load_persona_policy_snapshot(db, pid)
        user_prompt = build_policy_dream_input_prompt(
            persona_name=persona_name,
            soul_summary=soul_summary,
            existing_policies_text=existing_policies,
            persona_messages=msgs_by_pid.get(pid, []),
            persona_signals=sigs_by_pid.get(pid, []),
            stats=stats,
        )
        try:
            resp = await llm.chat(
                messages=[
                    {"role": "system", "content": POLICY_DREAMER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                tools=None,
                temperature=0.3,
            )
        except (LLMConfigurationError, OSError, RuntimeError, ValueError, TimeoutError) as exc:
            logger.warning("Layer-B policy consolidation LLM error for persona %s: %s", pid, exc)
            return total_upserted, f"llm_unavailable: {exc}"

        parsed = parse_dream_json(resp.content)
        if parsed is None:
            logger.warning("Layer-B policy consolidation invalid JSON for persona %s.", pid)
            return total_upserted, "invalid_json_output"

        raw_policies = parsed.get("policies")
        policies_list = raw_policies if isinstance(raw_policies, list) else []
        total_upserted += await apply_inferred_policies(
            db,
            policies_list,
            persona_id=pid,
            max_active=8,
            max_paused_auto=5,
            tombstones=tombstones,
        )

    return total_upserted, None


__all__ = ["run_layer_b_policy_consolidation"]
