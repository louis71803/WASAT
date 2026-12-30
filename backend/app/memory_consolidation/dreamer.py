"""L4 dual-track 'dreaming' consolidation engine (Layer A shared + Layer B per-persona)."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

import aiosqlite

from app.agent.persona import get_local_now
from app.agent.tombstones import load_tombstone_hashes
from app.core.database import get_db_connection
from app.core.events import ConversationTurnCompletedEvent, EventBus, event_bus
from app.core.locks import CONSOLIDATION_LOCK
from app.llm import factory as llm_factory
from app.llm.base import LLMConfigurationError
from app.llm.factory import get_llm_client_for_provider, get_llm_client_for_role
from app.memory_consolidation.context_loader import (
    count_pending_manual_diaries,
    fetch_new_manual_diaries,
)
from app.memory_consolidation.digest import generate_daily_auto_digest
from app.memory_consolidation.dreamer_policies import run_layer_b_policy_consolidation
from app.memory_consolidation.prompts import (
    DREAMER_SYSTEM_PROMPT,
    build_dream_input_prompt,
    parse_dream_json,
)
from app.memory_consolidation.schemas import (
    ConsolidationRunResponse,
    ConsolidationStatusResponse,
)
from app.memory_consolidation.signals import (
    count_unprocessed_signals,
    fetch_unprocessed_signals,
    mark_signals_processed,
)
from app.memory_consolidation.store import (
    apply_inferred_facts,
    apply_inferred_interests,
    apply_inferred_open_loops,
    apply_inferred_people,
    load_consolidation_config,
    save_consolidation_checkpoint,
    save_memory_brief,
)
from app.memory_consolidation.weekly_life import (
    collect_weekly_life_summary,
    save_weekly_life_week,
    should_collect_weekly_life_summary,
)

logger = logging.getLogger("memory_consolidation.dreamer")
consolidation_lock = CONSOLIDATION_LOCK


def _utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _is_cooldown_active(last_run_at: str | None, cooldown_hours: int, ref_utc: datetime) -> bool:
    if not last_run_at or cooldown_hours <= 0:
        return False
    try:
        last_dt = datetime.fromisoformat(last_run_at)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=UTC)
        return (ref_utc - last_dt) < timedelta(hours=cooldown_hours)
    except ValueError:
        return False


async def get_consolidation_status(db: aiosqlite.Connection) -> ConsolidationStatusResponse:
    """Return current L4 consolidation status and pending backlog counts."""
    cfg = await load_consolidation_config(db)
    watermark = int(cfg["watermark_message_id"])
    msg_row = await (
        await db.execute("SELECT COUNT(*) AS cnt FROM messages WHERE role = 'user' AND id > ?", (watermark,))
    ).fetchone()
    return ConsolidationStatusResponse(
        enabled=bool(cfg["enabled"]),
        auto_digest_enabled=bool(cfg["auto_digest_enabled"]),
        running=consolidation_lock.locked(),
        last_run_at=cfg["last_run_at"],
        watermark_message_id=watermark,
        pending_messages=int(msg_row["cnt"]) if msg_row else 0,
        pending_signals=await count_unprocessed_signals(db),
        pending_diaries=await count_pending_manual_diaries(db, str(cfg["diary_updated_at"])),
        cooldown_hours=int(cfg["cooldown_hours"]),
        min_new_messages=int(cfg["min_new_messages"]),
    )


async def run_consolidation(
    db: aiosqlite.Connection,
    *,
    force: bool = False,
    now_utc: datetime | None = None,
) -> ConsolidationRunResponse:
    """Execute dual-track L4 dreaming: Track A (objective shared) + Track B (per-persona policies)."""
    ref_utc = _utc_now(now_utc)
    cfg = await load_consolidation_config(db)
    watermark = int(cfg["watermark_message_id"])
    diary_wm = str(cfg["diary_updated_at"])

    if not force and not cfg["enabled"]:
        return ConsolidationRunResponse(status="skipped", reason="consolidation_disabled", new_watermark_message_id=watermark)
    if not force and _is_cooldown_active(cfg["last_run_at"], int(cfg["cooldown_hours"]), ref_utc):
        return ConsolidationRunResponse(status="skipped", reason="cooldown_active", new_watermark_message_id=watermark)
    if consolidation_lock.locked():
        return ConsolidationRunResponse(status="skipped", reason="already_running", new_watermark_message_id=watermark)

    async with consolidation_lock:
        now_local, _ = get_local_now(str(cfg["timezone"]), now_utc=ref_utc)
        yesterday_str = (now_local - timedelta(days=1)).date().isoformat()
        digest_created = await generate_daily_auto_digest(db, yesterday_str) if bool(cfg["auto_digest_enabled"]) else False

        msg_rows = await (
            await db.execute(
                """
                SELECT m.id, m.conversation_id, m.role, m.content, c.persona_id, p.name AS persona_name
                FROM messages m
                LEFT JOIN conversations c ON c.id = m.conversation_id
                LEFT JOIN personas p ON p.id = c.persona_id
                WHERE m.role IN ('user', 'assistant') AND m.id > ?
                ORDER BY m.id ASC LIMIT 120
                """,
                (watermark,),
            )
        ).fetchall()
        new_messages = [dict(r) for r in msg_rows]
        signals = await fetch_unprocessed_signals(db, limit=100)
        new_diaries = await fetch_new_manual_diaries(db, diary_wm, limit=10)
        needs_weekly_life, target_iso_week = await should_collect_weekly_life_summary(db, now_utc=ref_utc)
        weekly_summary = (
            await collect_weekly_life_summary(db, str(cfg["timezone"]), now_utc=ref_utc)
            if needs_weekly_life
            else ""
        )
        new_watermark = max([watermark, *(int(m["id"]) for m in new_messages)])
        new_diary_wm = max([diary_wm, *(str(d["updated_at"]) for d in new_diaries)]) if new_diaries else diary_wm
        now_iso = ref_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

        if not new_messages and not signals and not new_diaries and not weekly_summary:
            if digest_created:
                await save_consolidation_checkpoint(db, watermark_msg_id=watermark, last_run_at_iso=now_iso)
                return ConsolidationRunResponse(
                    status="completed", reason="auto_digest_only", digest_created=True, new_watermark_message_id=watermark
                )
            return ConsolidationRunResponse(status="skipped", reason="no_new_activity", new_watermark_message_id=watermark)

        user_prompt = await build_dream_input_prompt(
            db, new_messages, signals, ref_utc, new_diaries=new_diaries, weekly_life_summary=weekly_summary
        )
        try:
            llm = (
                await get_llm_client_for_provider(db, cfg["worker_provider_id"])
                if get_llm_client_for_provider is not llm_factory.get_llm_client_for_provider
                else await get_llm_client_for_role(db, "worker")
            )
            resp = await llm.chat(
                messages=[{"role": "system", "content": DREAMER_SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
                tools=None, temperature=0.3,
            )
        except (LLMConfigurationError, OSError, RuntimeError, ValueError, TimeoutError) as exc:
            logger.warning("L4 consolidation Worker LLM error: %s", exc)
            return ConsolidationRunResponse(
                status="error", reason=f"llm_unavailable: {exc}", digest_created=digest_created, new_watermark_message_id=watermark
            )

        parsed = parse_dream_json(resp.content)
        if parsed is None:
            logger.warning("L4 consolidation received invalid JSON from Worker LLM; preserving DB.")
            return ConsolidationRunResponse(
                status="error", reason="invalid_json_output", digest_created=digest_created, new_watermark_message_id=watermark
            )

        tombstones = await load_tombstone_hashes(db)
        supersede_raw = parsed.get("supersede_fact_keys")
        supersede_keys = supersede_raw if isinstance(supersede_raw, list) else []
        facts_cnt = await apply_inferred_facts(
            db, parsed.get("facts") or [], supersede_keys=supersede_keys, tombstones=tombstones
        )
        people_cnt = await apply_inferred_people(db, parsed.get("people") or [], tombstones=tombstones)
        latest_pid = next(
            (int(m["persona_id"]) for m in reversed(new_messages) if m.get("persona_id") is not None),
            None,
        )
        await apply_inferred_open_loops(
            db,
            parsed.get("new_open_loops"),
            parsed.get("resolve_open_loop_ids"),
            default_persona_id=latest_pid,
            tombstones=tombstones,
            now_utc=ref_utc,
        )
        await apply_inferred_interests(
            db, parsed.get("interest_signals"), tombstones=tombstones, now_utc=ref_utc
        )
        sig_ids = [int(s["id"]) for s in signals]
        brief_ok = await save_memory_brief(
            db, brief_md=str(parsed.get("brief_md") or ""), watermark_msg_id=new_watermark,
            signals_processed=len(sig_ids), now_iso=now_iso, tombstones=tombstones,
        )

        if needs_weekly_life:
            await save_weekly_life_week(db, target_iso_week)

        policies_cnt, track_b_err = await run_layer_b_policy_consolidation(
            db, llm, new_messages, signals, ref_utc, tombstones=tombstones
        )
        if track_b_err is not None:
            return ConsolidationRunResponse(
                status="error", reason=track_b_err, digest_created=digest_created, facts_upserted=facts_cnt,
                people_upserted=people_cnt, policies_upserted=policies_cnt, brief_updated=brief_ok,
                new_watermark_message_id=watermark,
            )

        processed_cnt = await mark_signals_processed(db, sig_ids)
        await save_consolidation_checkpoint(
            db, watermark_msg_id=new_watermark, last_run_at_iso=now_iso, diary_updated_at=new_diary_wm
        )
        return ConsolidationRunResponse(
            status="completed", digest_created=digest_created, facts_upserted=facts_cnt,
            people_upserted=people_cnt, policies_upserted=policies_cnt, brief_updated=brief_ok,
            signals_processed=processed_cnt, new_watermark_message_id=new_watermark,
        )


run_memory_consolidation = run_consolidation


async def _maybe_run_fast_consolidation() -> None:
    """Background fast-path check after conversation turn completes (independent short DB conn)."""
    if consolidation_lock.locked():
        return
    try:
        async with get_db_connection() as db:
            status = await get_consolidation_status(db)
            if not status.enabled or status.pending_messages < status.min_new_messages:
                return
            await run_consolidation(db, force=False)
    except (aiosqlite.Error, OSError, RuntimeError, ValueError) as exc:
        logger.warning("Fast-path consolidation background task error: %s", exc)


async def _on_conversation_turn_completed(_event: ConversationTurnCompletedEvent) -> None:
    """Non-blocking EventBus subscriber triggering fast-path check in background."""
    asyncio.create_task(_maybe_run_fast_consolidation())


def bind_consolidation_events(bus: EventBus | None = None) -> None:
    """Subscribe L4 fast-path consolidation to ConversationTurnCompletedEvent."""
    target = bus or event_bus
    target.subscribe(ConversationTurnCompletedEvent, _on_conversation_turn_completed)
