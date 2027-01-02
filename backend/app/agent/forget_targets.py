"""Target scanning, ID-based deletion, and summary formatting helpers for safe forget."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import aiosqlite

from app.agent.tombstones import split_topic_phrases
from app.stickers.catalog import resolve_collected_sticker_path

TARGET_TABLES: tuple[tuple[str, str, str], ...] = (
    ("facts", "fact_ids", "user_profile_facts"),
    ("people", "people_ids", "people_entities"),
    ("policies", "policy_ids", "relationship_policies"),
    ("embeddings", "embedding_ids", "memory_embeddings"),
    ("briefs", "brief_ids", "memory_briefs"),
    ("open_loops", "open_loop_ids", "open_loops"),
    ("interest_seeds", "interest_seed_ids", "interest_seeds"),
    ("shared_topics", "shared_topic_ids", "shared_topics"),
    ("stickers", "sticker_ids", "sticker_assets"),
    ("annual_answers", "annual_answer_ids", "annual_review_answers"),
    ("review_goals", "review_goal_ids", "review_goals"),
)
# Tables where we clear ONLY reflection/synthesis text columns, preserving report metrics rows.
SCRUB_TEXT_TARGETS: tuple[tuple[str, str, str, str, str], ...] = (
    ("monthly_reflections", "monthly_reflection_ids", "monthly_reports", "reflection_json", "NULL"),
    ("annual_syntheses", "annual_synthesis_ids", "annual_reviews", "reflection_synthesis_md", "''"),
)
OPTIONAL_COUNT_KEYS = frozenset(
    {
        "open_loops",
        "interest_seeds",
        "shared_topics",
        "stickers",
        "annual_answers",
        "review_goals",
        "monthly_reflections",
        "annual_syntheses",
        "habit_entries",
        "weekly_reviews",
    }
)
OPTIONAL_COUNT_PAIRS: tuple[tuple[str, str], ...] = (
    ("open_loops", "open_loop_ids"),
    ("interest_seeds", "interest_seed_ids"),
    ("shared_topics", "shared_topic_ids"),
    ("stickers", "sticker_ids"),
    ("annual_answers", "annual_answer_ids"),
    ("review_goals", "review_goal_ids"),
    ("monthly_reflections", "monthly_reflection_ids"),
    ("annual_syntheses", "annual_synthesis_ids"),
    ("habit_entries", "habit_entry_ids"),
    ("weekly_reviews", "weekly_review_ids"),
)


def build_search_terms(topic: str, keywords: list[str] | None) -> list[str]:
    """Expand topic and optional keywords into deduplicated lowercase phrases."""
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


async def collect_target_ids(db: aiosqlite.Connection, terms: list[str]) -> dict[str, Any]:
    """Read-only scan across memory layers, review answers/goals, and stickers collecting ONLY row IDs."""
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
        "sticker_ids": await _scan_matching_ids(db, "sticker_assets", ("filename", "tags_json"), terms),
        "annual_answer_ids": await _scan_matching_ids(db, "annual_review_answers", ("answer_md",), terms),
        "review_goal_ids": await _scan_matching_ids(
            db, "review_goals", ("title", "why_note", "reflection_note", "adjustment_log_json"), terms
        ),
        "monthly_reflection_ids": await _scan_matching_ids(db, "monthly_reports", ("reflection_json",), terms),
        "annual_synthesis_ids": await _scan_matching_ids(
            db, "annual_reviews", ("reflection_synthesis_md",), terms
        ),
        "habit_entry_ids": await _scan_matching_ids(
            db, "habit_entries", ("summary", "content_md", "tags_json", "metrics_json"), terms
        ),
        "weekly_review_ids": await _scan_matching_ids(
            db, "weekly_reviews", ("user_reflection", "companion_summary", "triage_json", "goal_proposals_json"), terms
        ),
        "uncleanable_messages_count": await _count_matching_rows(db, "messages", ("content",), terms),
        "uncleanable_diaries_count": await _count_matching_rows(
            db, "diary_entries", ("title", "content", "agent_feedback"), terms
        ),
    }


def format_forget_summary(prefix: str, counts: dict[str, int]) -> str:
    """Format human-readable Chinese scope summary across core and optional tables."""
    extras = "".join(
        f"、{counts[k]} 筆{label}"
        for k, label in (
            ("open_loops", "惦記事項"),
            ("interest_seeds", "興趣種子"),
            ("shared_topics", "已分享話題"),
            ("stickers", "收錄梗圖"),
            ("annual_answers", "年回顧作答"),
            ("review_goals", "回顧目標"),
            ("monthly_reflections", "月報反思"),
            ("annual_syntheses", "年報提煉"),
            ("habit_entries", "習慣筆記"),
            ("weekly_reviews", "週回顧反思"),
        )
        if counts.get(k, 0) > 0
    )
    return (
        f"{prefix} {counts['facts']} 筆事實、{counts['people']} 筆人物、"
        f"{counts['policies']} 筆策略、{counts['embeddings']} 筆向量、{counts['briefs']} 筆簡報{extras}"
    )


async def _unlink_collected_sticker_files(db: aiosqlite.Connection, ids: list[int]) -> None:
    if not ids:
        return
    ph = ",".join("?" for _ in ids)
    try:
        rows = await (
            await db.execute(f"SELECT source, storage_path FROM sticker_assets WHERE id IN ({ph})", ids)
        ).fetchall()
    except aiosqlite.OperationalError:
        return
    for r in rows:
        if str(r["source"]) == "collected":
            disk_path = resolve_collected_sticker_path(str(r["storage_path"]))
            if disk_path is not None and disk_path.exists() and disk_path.is_file():
                disk_path.unlink(missing_ok=True)


async def delete_and_verify_targets(
    db: aiosqlite.Connection, payload: dict[str, Any]
) -> tuple[dict[str, int], int]:
    """Delete rows strictly by IDs (or scrub reflection columns) and verify 0 residuals."""
    deleted: dict[str, int] = {}
    residual = 0
    for count_key, id_key, table in TARGET_TABLES:
        ids = [int(i) for i in payload.get(id_key, [])]
        if not ids:
            if count_key not in OPTIONAL_COUNT_KEYS:
                deleted[count_key] = 0
            continue
        if table == "sticker_assets":
            await _unlink_collected_sticker_files(db, ids)
        ph = ",".join("?" for _ in ids)
        if table == "review_goals":
            await db.execute(
                f"UPDATE review_goals SET parent_goal_id = NULL, updated_at = datetime('now') "
                f"WHERE parent_goal_id IN ({ph})",
                ids,
            )
        cur = await db.execute(f"DELETE FROM {table} WHERE id IN ({ph})", ids)
        deleted[count_key] = cur.rowcount or 0
        chk = await (await db.execute(f"SELECT COUNT(*) AS cnt FROM {table} WHERE id IN ({ph})", ids)).fetchone()
        residual += int(chk["cnt"]) if chk else 0

    for count_key, id_key, table, col, cleared_sql in SCRUB_TEXT_TARGETS:
        ids = [int(i) for i in payload.get(id_key, [])]
        if not ids:
            continue
        ph = ",".join("?" for _ in ids)
        cur = await db.execute(f"UPDATE {table} SET {col} = {cleared_sql} WHERE id IN ({ph})", ids)
        deleted[count_key] = cur.rowcount or 0
        chk_sql = (
            f"SELECT COUNT(*) AS cnt FROM {table} WHERE id IN ({ph}) "
            f"AND COALESCE({col}, '') != ''"
        )
        chk = await (await db.execute(chk_sql, ids)).fetchone()
        residual += int(chk["cnt"]) if chk else 0

    habit_entry_ids = [int(i) for i in payload.get("habit_entry_ids", [])]
    if habit_entry_ids:
        ph = ",".join("?" for _ in habit_entry_ids)
        log_rows = await (
            await db.execute(
                f"SELECT habit_log_id FROM habit_entries WHERE id IN ({ph}) AND habit_log_id IS NOT NULL",
                habit_entry_ids,
            )
        ).fetchall()
        cur = await db.execute(
            f"UPDATE habit_entries SET summary = '', content_md = '', tags_json = '[]', metrics_json = '{{}}', "
            f"updated_at = datetime('now') WHERE id IN ({ph})",
            habit_entry_ids,
        )
        deleted["habit_entries"] = cur.rowcount or 0
        paired_log_ids = [int(r["habit_log_id"]) for r in log_rows]
        if paired_log_ids:
            lph = ",".join("?" for _ in paired_log_ids)
            await db.execute(f"UPDATE habit_logs SET note = '' WHERE id IN ({lph})", paired_log_ids)
        chk = await (
            await db.execute(
                f"SELECT COUNT(*) AS cnt FROM habit_entries WHERE id IN ({ph}) "
                f"AND (summary != '' OR content_md != '' OR tags_json != '[]' OR metrics_json != '{{}}')",
                habit_entry_ids,
            )
        ).fetchone()
        residual += int(chk["cnt"]) if chk else 0

    weekly_review_ids = [int(i) for i in payload.get("weekly_review_ids", [])]
    if weekly_review_ids:
        ph = ",".join("?" for _ in weekly_review_ids)
        cur = await db.execute(
            f"UPDATE weekly_reviews SET user_reflection = '', companion_summary = '', "
            f"triage_json = '[]', goal_proposals_json = '[]', updated_at = datetime('now') "
            f"WHERE id IN ({ph})",
            weekly_review_ids,
        )
        deleted["weekly_reviews"] = cur.rowcount or 0
        chk = await (
            await db.execute(
                f"SELECT COUNT(*) AS cnt FROM weekly_reviews WHERE id IN ({ph}) "
                f"AND (user_reflection != '' OR companion_summary != '' OR triage_json != '[]' OR goal_proposals_json != '[]')",
                weekly_review_ids,
            )
        ).fetchone()
        residual += int(chk["cnt"]) if chk else 0
    return deleted, residual
