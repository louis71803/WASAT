"""Two-stage safe forget pipeline (Forget != Delete) with CONSOLIDATION_LOCK and hash tombstones."""

import json
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from app.agent.tombstones import (
    extract_topic_hashes,
    split_topic_phrases,
    upsert_tombstone,
)
from app.core.locks import CONSOLIDATION_LOCK

PLAN_TTL_MINUTES = 10
IRREVERSIBLE_NOTICE = "此操作屬不可逆操作，將永久撤銷命中的 L1 畫像事實、人物檔案、相處策略、語意向量索引與近況簡報，執行後無法復原。"
CANNOT_CLEAN_NOTICE = (
    "主聊天室歷史訊息原文（messages）與手寫日記原文（diary_entries）不會被整串刪除，"
    "但系統將寫入不可逆 SHA-256 雜湊墓碑防止未來做夢重抽；若需清除主對話原文，請另行整串刪除該會話。"
)
WRITEBACK_TASKS_NOTICE = "執行遺忘前系統將先鎖定並等待任何正在進行的 L4 做夢背景寫回任務停止，避免邊刪邊寫回。"
CONFIRMATION_RULE = "沉默、含糊回應或只同意一半都不算確認；必須明確完整確認後才可執行遺忘。"

_TARGET_TABLES: tuple[tuple[str, str, str], ...] = (
    ("facts", "fact_ids", "user_profile_facts"),
    ("people", "people_ids", "people_entities"),
    ("policies", "policy_ids", "relationship_policies"),
    ("embeddings", "embedding_ids", "memory_embeddings"),
    ("briefs", "brief_ids", "memory_briefs"),
    ("open_loops", "open_loop_ids", "open_loops"),
    ("interest_seeds", "interest_seed_ids", "interest_seeds"),
    ("shared_topics", "shared_topic_ids", "shared_topics"),
)
_OPTIONAL_COUNT_KEYS = frozenset({"open_loops", "interest_seeds", "shared_topics"})


def _utc_now(now_utc: datetime | None = None) -> datetime:
    base = now_utc or datetime.now(UTC)
    return base.replace(tzinfo=UTC) if base.tzinfo is None else base.astimezone(UTC)


def _build_search_terms(topic: str, keywords: list[str] | None) -> list[str]:
    terms = split_topic_phrases(topic)
    for kw in keywords or []:
        for phrase in split_topic_phrases(kw):
            if phrase not in terms:
                terms.append(phrase)
    return terms


def _matches_any(fields: Sequence[str | None], terms: list[str]) -> bool:
    haystack = " ".join((f or "") for f in fields).lower()
    return bool(haystack.strip()) and any(term in haystack for term in terms)


async def _scan_matching_ids(
    db: aiosqlite.Connection, table: str, cols: tuple[str, ...], terms: list[str]
) -> list[int]:
    try:
        rows = await (await db.execute(f"SELECT id, {', '.join(cols)} FROM {table}")).fetchall()
    except aiosqlite.OperationalError:
        return []
    return [int(r["id"]) for r in rows if _matches_any([r[c] for c in cols], terms)]


async def _count_matching_rows(
    db: aiosqlite.Connection, table: str, cols: tuple[str, ...], terms: list[str]
) -> int:
    rows = await (await db.execute(f"SELECT {', '.join(cols)} FROM {table}")).fetchall()
    return sum(1 for r in rows if _matches_any([r[c] for c in cols], terms))


async def _collect_target_ids(db: aiosqlite.Connection, terms: list[str]) -> dict[str, Any]:
    """Read-only scan across memory layers collecting ONLY row IDs and uncleanable counts."""
    return {
        "fact_ids": await _scan_matching_ids(
            db, "user_profile_facts", ("category", "fact_key", "fact_value", "previous_value", "evidence_quote"), terms
        ),
        "people_ids": await _scan_matching_ids(
            db, "people_entities", ("name", "aliases_json", "relationship", "summary", "notes"), terms
        ),
        "policy_ids": await _scan_matching_ids(
            db, "relationship_policies", ("policy_key", "category", "instruction"), terms
        ),
        "embedding_ids": await _scan_matching_ids(db, "memory_embeddings", ("content_preview",), terms),
        "brief_ids": await _scan_matching_ids(db, "memory_briefs", ("brief_md",), terms),
        "open_loop_ids": await _scan_matching_ids(db, "open_loops", ("title", "context_note"), terms),
        "interest_seed_ids": await _scan_matching_ids(db, "interest_seeds", ("topic", "source_hint"), terms),
        "shared_topic_ids": await _scan_matching_ids(db, "shared_topics", ("title", "topic"), terms),
        "uncleanable_messages_count": await _count_matching_rows(db, "messages", ("content",), terms),
        "uncleanable_diaries_count": await _count_matching_rows(
            db, "diary_entries", ("title", "content", "agent_feedback"), terms
        ),
    }


def _format_summary(prefix: str, counts: dict[str, int]) -> str:
    extras = "".join(
        f"、{counts[k]} 筆{label}"
        for k, label in (("open_loops", "惦記事項"), ("interest_seeds", "興趣種子"), ("shared_topics", "已分享話題"))
        if counts.get(k, 0) > 0
    )
    return (
        f"{prefix} {counts['facts']} 筆事實、{counts['people']} 筆人物、"
        f"{counts['policies']} 筆策略、{counts['embeddings']} 筆向量、{counts['briefs']} 筆簡報{extras}"
    )


async def plan_forget_memory(
    db: aiosqlite.Connection,
    topic: str,
    keywords: list[str] | None = None,
    *,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Stage 1 (Read-Only): inventory affected IDs & uncleanable counts, persist 10-min TTL plan."""
    clean_topic = (topic or "").strip()
    if not clean_topic:
        raise ValueError("Topic must not be empty.")

    terms = _build_search_terms(clean_topic, keywords)
    payload = await _collect_target_ids(db, terms)
    topic_hash, keyword_hashes = extract_topic_hashes(clean_topic, keywords)

    ref_utc = _utc_now(now_utc)
    created_iso = ref_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_iso = (ref_utc + timedelta(minutes=PLAN_TTL_MINUTES)).strftime("%Y-%m-%dT%H:%M:%SZ")
    plan_token = uuid.uuid4().hex[:16]

    counts = {
        "facts": len(payload["fact_ids"]),
        "people": len(payload["people_ids"]),
        "policies": len(payload["policy_ids"]),
        "embeddings": len(payload["embedding_ids"]),
        "briefs": len(payload["brief_ids"]),
        "uncleanable_messages": int(payload["uncleanable_messages_count"]),
        "uncleanable_diaries": int(payload["uncleanable_diaries_count"]),
    }
    for key, id_key in (("open_loops", "open_loop_ids"), ("interest_seeds", "interest_seed_ids"), ("shared_topics", "shared_topic_ids")):
        if payload[id_key]:
            counts[key] = len(payload[id_key])
    scope_summary = _format_summary("將撤銷", counts)

    await db.execute(
        """
        INSERT INTO forget_plans (
            plan_token, topic_hash, keyword_hashes_json, target_payload_json,
            scope_summary, status, expires_at, created_at
        )
        VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
        """,
        (plan_token, topic_hash, json.dumps(keyword_hashes), json.dumps(payload), scope_summary, expires_iso, created_iso),
    )
    await db.commit()

    return {
        "plan_token": plan_token,
        "status": "pending",
        "expires_at": expires_iso,
        "scope_summary": scope_summary,
        "counts": counts,
        "irreversible_notice": IRREVERSIBLE_NOTICE,
        "cannot_clean_notice": CANNOT_CLEAN_NOTICE,
        "writeback_tasks_notice": WRITEBACK_TASKS_NOTICE,
        "confirmation_rule": CONFIRMATION_RULE,
    }


async def _delete_and_verify(
    db: aiosqlite.Connection, payload: dict[str, Any]
) -> tuple[dict[str, int], int]:
    deleted: dict[str, int] = {}
    residual = 0
    for count_key, id_key, table in _TARGET_TABLES:
        ids = [int(i) for i in payload.get(id_key, [])]
        if not ids:
            if count_key not in _OPTIONAL_COUNT_KEYS:
                deleted[count_key] = 0
            continue
        ph = ",".join("?" for _ in ids)
        cur = await db.execute(f"DELETE FROM {table} WHERE id IN ({ph})", ids)
        deleted[count_key] = cur.rowcount or 0
        chk = await (await db.execute(f"SELECT COUNT(*) AS cnt FROM {table} WHERE id IN ({ph})", ids)).fetchone()
        residual += int(chk["cnt"]) if chk else 0
    return deleted, residual


def _result(
    plan_token: str,
    status: str,
    message: str,
    *,
    cleaned_verified: bool = False,
    tombstone_written: bool = False,
    deleted_counts: dict[str, int] | None = None,
) -> dict[str, Any]:
    return {
        "plan_token": plan_token,
        "status": status,
        "cleaned_verified": cleaned_verified,
        "tombstone_written": tombstone_written,
        "deleted_counts": deleted_counts or {"facts": 0, "people": 0, "policies": 0, "embeddings": 0, "briefs": 0},
        "message": message,
    }


async def execute_forget_plan(
    db: aiosqlite.Connection,
    plan_token: str,
    confirmed: bool,
    *,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Stage 2: lock consolidation, delete strictly by IDs, write tombstone, and verify zero residuals."""
    if confirmed is not True:
        return _result(
            plan_token, "rejected", "必須明確確認（confirmed=true）才可執行遺忘；沉默、含糊或只同意一半均拒絕執行。"
        )

    row = await (await db.execute("SELECT * FROM forget_plans WHERE plan_token = ?", (plan_token.strip(),))).fetchone()
    if not row:
        return _result(plan_token, "not_found", "找不到對應的遺忘計畫代碼，請重新盤點。")

    plan_status = str(row["status"])
    if plan_status != "pending":
        done = plan_status == "completed"
        return _result(
            plan_token, plan_status, f"此遺忘計畫目前狀態為 {plan_status}，無法重複執行。",
            cleaned_verified=done, tombstone_written=done,
        )

    ref_utc = _utc_now(now_utc)
    now_iso = ref_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        expires_dt = datetime.fromisoformat(str(row["expires_at"]))
        expires_dt = expires_dt.replace(tzinfo=UTC) if expires_dt.tzinfo is None else expires_dt
    except ValueError:
        expires_dt = ref_utc - timedelta(seconds=1)
    if ref_utc > expires_dt:
        await db.execute("UPDATE forget_plans SET status = 'expired' WHERE id = ?", (row["id"],))
        await db.commit()
        return _result(plan_token, "expired", "此遺忘計畫已超過 10 分鐘效期並標記為過期，請重新執行唯讀盤點。")

    async with CONSOLIDATION_LOCK:
        tombstone_ok = False
        deleted = {"facts": 0, "people": 0, "policies": 0, "embeddings": 0, "briefs": 0}
        try:
            payload = json.loads(str(row["target_payload_json"] or "{}"))
            kw_hashes = json.loads(str(row["keyword_hashes_json"] or "[]"))
            kw_list = [str(h) for h in kw_hashes] if isinstance(kw_hashes, list) else []
            deleted, residual = await _delete_and_verify(db, payload)
            tombstone_ok = await upsert_tombstone(
                db, str(row["topic_hash"]), kw_list, _format_summary("已撤銷", deleted), now_iso
            )
            cleaned_verified = residual == 0 and tombstone_ok
            final_status = "completed" if cleaned_verified else "partial_failed"
            await db.execute(
                "UPDATE forget_plans SET status = ?, executed_at = ? WHERE id = ?",
                (final_status, now_iso, row["id"]),
            )
            await db.commit()
            msg = (
                "已撤銷目標事實鏈、寫入不可逆防寫回雜湊墓碑，並驗證檢索索引清理完成。"
                if cleaned_verified
                else "警告：部分項目尚未清理乾淨或墓碑驗證未通過，請檢查後重試。"
            )
            return _result(
                plan_token, final_status, msg,
                cleaned_verified=cleaned_verified, tombstone_written=tombstone_ok, deleted_counts=deleted,
            )
        except (aiosqlite.Error, ValueError, TypeError) as exc:
            await db.execute(
                "UPDATE forget_plans SET status = 'partial_failed', executed_at = ? WHERE id = ?",
                (now_iso, row["id"]),
            )
            await db.commit()
            return _result(
                plan_token, "partial_failed", f"警告：遺忘執行中途發生異常，尚未清理乾淨（{exc}）。",
                tombstone_written=tombstone_ok, deleted_counts=deleted,
            )
