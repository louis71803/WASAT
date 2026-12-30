"""Controlled Agent conversation loop (max_steps=6) with Gate 1/2, bubbles, and HITL drafts."""

import json
from collections.abc import AsyncIterator
from typing import Any

import aiosqlite

from app.agent import living_context, sticker_hook
from app.agent.attachments import (
    attach_shared_refs_to_message,
    bind_attachments_to_message,
    validate_attachment_ids_for_turn,
)
from app.agent.bubbles import split_into_bubbles, strip_echoed_timestamps
from app.agent.conversations import get_conversation_detail, list_conversations
from app.agent.daily_rotation import build_previous_day_context_block
from app.agent.history import (
    HISTORY_MESSAGE_WINDOW,
    ensure_conversation,
    load_history_messages,
    load_turn_context_snapshot,
    persist_tool_call_message,
    persist_tool_result_message,
)
from app.agent.hybrid_search import build_auto_recall_block
from app.agent.memory import format_l1_profile_markdown
from app.agent.persona import build_system_prompt
from app.agent.schemas import AttachmentSummary, ToolReceipt
from app.agent.sync_runner import (
    build_decision_user_input,
    format_sse_event,
    invoke_llm_step_with_recovery,
    is_bubble_split_enabled,
    record_shared_attachment_id,
    resolve_avatar_cue_dict,
    resolve_conversation_id,
    run_agent_chat_sync,
)
from app.agent.tool_receipts import build_tool_receipt, format_tool_result_for_llm
from app.agent.tool_selector import (
    build_active_tools_for_turn,
    build_recent_history_summary,
    collect_active_state_locks,
    format_turn_guidance_hint,
)
from app.agent.tools import StepOutcome, dispatch_agent_tool
from app.agent.vector_memory import MIN_MESSAGE_INDEX_LEN
from app.agent.vision_bridge import PreparedMultimodalTurn, prepare_multimodal_turn
from app.agent.web_tools import TurnWebSecurityState
from app.core.events import (
    ConversationTurnCompletedEvent,
    MemoryIndexRequestedEvent,
    UserRepliedEvent,
    event_bus,
)
from app.core.locks import get_conversation_lock
from app.decision.service import decide_turn_routing
from app.llm.factory import create_llm_client
from app.llm.sampling import select_turn_sampling_profile

MAX_AGENT_STEPS = 6

# Compatibility aliases for tests and external callers
_ensure_conversation = ensure_conversation
_load_history_messages = load_history_messages


async def stream_agent_chat(
    db: aiosqlite.Connection,
    user_message: str,
    conversation_id: int | None = None,
    channel: str = "web",
    max_steps: int = MAX_AGENT_STEPS,
    attachment_ids: list[int] | None = None,
) -> AsyncIterator[str]:
    """Run the Agent loop up to max_steps=6 with Gate 1 routing, Gate 2 guard, and SSE frames."""
    title_seed = user_message.strip() or ("附件對話" if attachment_ids else "New Conversation")
    conv_id = await resolve_conversation_id(db, conversation_id, title_seed, channel)
    yield format_sse_event("meta", {"conversation_id": conv_id})

    async with get_conversation_lock(conv_id):
        await event_bus.publish(UserRepliedEvent(channel=channel, conversation_id=conv_id))

        (
            is_first_chat,
            current_conv_msg_count,
            recent_message_ids,
            elapsed_gap_hint,
            history,
        ) = await load_turn_context_snapshot(db, conv_id, limit=HISTORY_MESSAGE_WINDOW)
        user_ins = await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'user', ?)",
            (conv_id, user_message),
        )
        user_msg_id = user_ins.lastrowid
        await db.commit()
        if user_msg_id and len(user_message.strip()) >= MIN_MESSAGE_INDEX_LEN:
            await event_bus.publish(
                MemoryIndexRequestedEvent(source_type="message", source_id=int(user_msg_id), conversation_id=conv_id)
            )

        bound_atts: list[AttachmentSummary] = []
        prepared = PreparedMultimodalTurn(augmented_user_text=user_message)
        if attachment_ids and user_msg_id:
            bound_atts = await bind_attachments_to_message(db, attachment_ids, conv_id, int(user_msg_id))
            prepared = await prepare_multimodal_turn(db, user_message, bound_atts)
            if bound_atts and not prepared.direct_fast_path:
                bound_atts = await validate_attachment_ids_for_turn(db, [a.id for a in bound_atts])
        sent_meme, want_sticker = await sticker_hook.record_turn_sticker_signal(db, user_message, bound_atts)

        # Gate 1: collect active state hard locks, then run optional Decision router
        locked_domains, lock_hints = await collect_active_state_locks(
            db, conv_id, history, bound_atts, fast_path=prepared.direct_fast_path, user_message=user_message
        )
        turn_decision = await decide_turn_routing(
            db,
            user_text=build_decision_user_input(user_message, bound_atts),
            recent_summary=build_recent_history_summary(history),
            active_locks_hint=", ".join(lock_hints),
        )
        if turn_decision.used_fallback:
            selected_domains: set[str] | None = None
            needs_recall = True
            tone_guidance = ""
        else:
            selected_domains = set(turn_decision.tool_domains)
            needs_recall = turn_decision.needs_memory_recall
            tone_guidance = format_turn_guidance_hint(
                turn_decision.user_mood_energy,
                turn_decision.tone_hint,
                turn_decision.target_file_categories,
            )

        recalled_block = ""
        if needs_recall:
            recall_query = user_message.strip() or next(
                ((a.extracted_text or "")[:200] for a in bound_atts if a.extracted_text), ""
            )
            recalled_block = await build_auto_recall_block(db, recall_query, conv_id, recent_message_ids)

        active_tools, final_domains = await build_active_tools_for_turn(db, selected_domains, locked_domains)
        l1_block = await format_l1_profile_markdown(db)
        prev_ctx_block = await build_previous_day_context_block(db, conv_id, current_conv_msg_count)
        mood_energy = "neutral" if turn_decision.used_fallback else turn_decision.user_mood_energy
        living_ctx = await living_context.prepare_turn_living_context(db, conversation_id=conv_id, user_text=user_message, current_conv_msg_count=current_conv_msg_count, mood_energy=mood_energy, selected_domains=selected_domains)
        sys_prompt = await build_system_prompt(
            db, l1_profile_block=l1_block, is_first_conversation=is_first_chat,
            recalled_memory_block=recalled_block, previous_context_block=prev_ctx_block,
            tone_hint=tone_guidance, include_firefly_context=("finance" in final_domains),
            conversation_id=conv_id, elapsed_gap_hint=elapsed_gap_hint, living_context_block=living_ctx,
        )

        user_turn: dict[str, Any] = {"role": "user", "content": prepared.augmented_user_text}
        if prepared.inline_content_parts:
            user_turn["content_parts"] = prepared.inline_content_parts
        messages: list[dict[str, Any]] = [{"role": "system", "content": sys_prompt}, *history, user_turn]

        llm = await create_llm_client(db)
        step = 0
        final_reply = ""
        planned_forget_in_this_turn = False
        used_tool_names: list[str] = []
        turn_receipts: list[ToolReceipt] = []
        shared_attachment_ids: list[int] = []
        had_llm_error = False
        tool_sticker: dict[str, Any] | None = None
        web_sec = TurnWebSecurityState.from_user_message(user_message)

        while step < max_steps:
            step += 1
            step_sampling = select_turn_sampling_profile(
                step=step - 1, used_tools_count=len(used_tool_names),
                active_action_domains_count=len(final_domains), decision_routed=selected_domains is not None,
            )
            resp, prepared, step_err = await invoke_llm_step_with_recovery(
                db, llm, step=step, messages=messages, active_tools=active_tools,
                prepared=prepared, user_message=user_message, bound_atts=bound_atts, sampling=step_sampling,
            )
            if step_err is not None or resp is None:
                had_llm_error = True
                final_reply = step_err or "LLM 呼叫失敗，請稍後再試。"
                yield format_sse_event("text_delta", {"delta": final_reply})
                break

            if not resp.tool_calls:
                final_reply = strip_echoed_timestamps(resp.content.strip())
                if final_reply:
                    yield format_sse_event("text_delta", {"delta": final_reply})
                break

            assistant_tc_payload = [
                {"id": tc.id, "type": "function", "function": {"name": tc.name, "arguments": tc.arguments_json}}
                for tc in resp.tool_calls
            ]
            cleaned_mid = strip_echoed_timestamps(resp.content or "")
            messages.append({"role": "assistant", "content": cleaned_mid, "tool_calls": assistant_tc_payload})
            await persist_tool_call_message(db, conv_id, cleaned_mid, assistant_tc_payload)

            for tc in resp.tool_calls:
                try:
                    parsed_args = json.loads(tc.arguments_json) if tc.arguments_json else {}
                except json.JSONDecodeError:
                    parsed_args = {}

                yield format_sse_event("tool_call", {"id": tc.id, "tool_name": tc.name, "arguments": parsed_args})
                used_tool_names.append(tc.name)
                if tc.name == "execute_forget_plan" and planned_forget_in_this_turn:
                    outcome = StepOutcome(
                        data={
                            "plan_token": str(parsed_args.get("plan_token", "")),
                            "status": "rejected_same_turn",
                            "cleaned_verified": False,
                            "tombstone_written": False,
                            "message": "禁止在同一輪盤點後直接執行遺忘，必須先完整說明影響範圍並等待使用者於下一輪親口確認後才能執行。",
                        }
                    )
                else:
                    outcome = await dispatch_agent_tool(
                        db, tc.name, parsed_args, conv_id, channel, user_message, web_security=web_sec
                    )
                    if tc.name == "plan_forget_memory":
                        planned_forget_in_this_turn = True

                yield format_sse_event("tool_result", {"id": tc.id, "tool_name": tc.name, "result": outcome.data})
                record_shared_attachment_id(shared_attachment_ids, tc.name, outcome.data)
                tool_sticker = sticker_hook.extract_tool_selected_sticker(tc.name, outcome.data) or tool_sticker
                if outcome.draft_card is not None:
                    yield format_sse_event("transaction_draft", outcome.draft_card)

                raw_result_str = json.dumps(outcome.data, ensure_ascii=False)
                receipt = build_tool_receipt(tc.name, parsed_args, raw_result_str)
                if receipt is not None:
                    turn_receipts.append(receipt)
                await persist_tool_result_message(db, conv_id, tc.id, tc.name, outcome.data)
                messages.append({
                    "role": "tool", "tool_call_id": tc.id, "name": tc.name,
                    "content": format_tool_result_for_llm(tc.name, parsed_args, raw_result_str),
                })
        else:
            if not final_reply:
                final_reply = "已達單輪工具呼叫步數上限（max_steps=6），請確認目前結果或繼續指示。"
                yield format_sse_event("text_delta", {"delta": final_reply})

        final_reply = strip_echoed_timestamps(final_reply)
        bubbles = split_into_bubbles(final_reply, enabled=await is_bubble_split_enabled(db))
        asst_ins = await db.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (?, 'assistant', ?)",
            (conv_id, final_reply),
        )
        asst_msg_id = asst_ins.lastrowid
        await db.execute("UPDATE conversations SET updated_at = datetime('now') WHERE id = ?", (conv_id,))
        await db.commit()
        if asst_msg_id and len(final_reply.strip()) >= MIN_MESSAGE_INDEX_LEN:
            await event_bus.publish(
                MemoryIndexRequestedEvent(source_type="message", source_id=int(asst_msg_id), conversation_id=conv_id)
            )
        shared_attachments: list[dict[str, Any]] = []
        if asst_msg_id and shared_attachment_ids:
            shared_attachments = await attach_shared_refs_to_message(db, int(asst_msg_id), shared_attachment_ids)
            if shared_attachments:
                yield format_sse_event("assistant_attachments", {"attachments": shared_attachments})
        if asst_msg_id:
            await event_bus.publish(ConversationTurnCompletedEvent(conversation_id=conv_id, message_id=int(asst_msg_id)))
        avatar_cue_dict = await resolve_avatar_cue_dict(
            db, user_text=user_message, assistant_reply=final_reply,
            tool_names_used=used_tool_names, mood_energy=mood_energy, had_error=had_llm_error,
        )
        await living_context.persist_turn_mood_residue(db, conv_id, avatar_cue_dict)
        if avatar_cue_dict is not None:
            yield format_sse_event("avatar_cue", avatar_cue_dict)
        reply_sticker = await sticker_hook.resolve_and_persist_reply_sticker(db, assistant_msg_id=int(asst_msg_id) if asst_msg_id else None, user_text=user_message, assistant_reply=final_reply, avatar_cue_dict=avatar_cue_dict, user_mood_energy=mood_energy, used_tool_names=used_tool_names, explicit_request=want_sticker, user_sent_meme=sent_meme, tool_selected_sticker=tool_sticker)
        if reply_sticker is not None:
            yield format_sse_event("assistant_sticker", {"sticker": reply_sticker})
        receipt_dicts = [r.model_dump() for r in turn_receipts]
        if receipt_dicts:
            yield format_sse_event("tool_receipts", {"receipts": receipt_dicts})
        done_payload: dict[str, Any] = {
            "conversation_id": conv_id, "message_id": int(asst_msg_id) if asst_msg_id else None,
            "steps_used": step, "bubbles": bubbles, "attachments": shared_attachments,
            "tool_receipts": receipt_dicts, **({"sticker": reply_sticker} if reply_sticker else {}),
        }
        if avatar_cue_dict is not None:
            done_payload["avatar_cue"] = avatar_cue_dict
        yield format_sse_event("done", done_payload)


__all__ = [
    "HISTORY_MESSAGE_WINDOW",
    "_ensure_conversation",
    "_load_history_messages",
    "get_conversation_detail",
    "list_conversations",
    "run_agent_chat_sync",
    "stream_agent_chat",
]
