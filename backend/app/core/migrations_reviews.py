"""Idempotent M15H migrations for reviews, cross-year goals, investment snapshots, and Q30->A12."""

from collections import defaultdict

import aiosqlite

from app.core.schema_ddl_reviews import REVIEWS_SCHEMA_SQL

_MIGRATION_Q30_TO_A12_KEY = "migration_annual_q30_to_a12_v1"
_MIGRATION_GOALS_6X3_KEY = "migration_review_goals_6x3_v1"

_GOAL_NEW_COLUMNS: tuple[tuple[str, str], ...] = (
    ("parent_goal_id", "INTEGER NULL"),
    ("life_domain", "TEXT NOT NULL DEFAULT 'self_growth'"),
    ("goal_nature", "TEXT NOT NULL DEFAULT 'milestone'"),
    ("progress_current", "INTEGER NOT NULL DEFAULT 0"),
    ("progress_target", "INTEGER NOT NULL DEFAULT 1"),
    ("adjustment_log_json", "TEXT NOT NULL DEFAULT '[]'"),
)


def _infer_life_domain_from_category(raw_cat: str) -> str:
    cleaned = (raw_cat or "").strip().lower()
    if any(k in cleaned for k in ("工作", "學習", "職涯", "學業", "留學", "行政", "work", "study", "career")):
        return "career_study"
    if any(k in cleaned for k in ("財務", "理財", "資產", "投資", "finance", "money", "asset")):
        return "finance_assets"
    if any(k in cleaned for k in ("健康", "運動", "體態", "健身", "health", "fitness", "energy")):
        return "health_energy"
    if any(k in cleaned for k in ("人際", "關係", "家庭", "感情", "交友", "relationship", "family")):
        return "relationships"
    if any(k in cleaned for k in ("生活", "休閒", "心靈", "日常", "旅遊", "life", "mind", "hobby")):
        return "lifestyle_mind"
    return "self_growth"


def _infer_goal_nature(goal_type: str, linked_habit_id: object) -> str:
    if linked_habit_id is not None or (goal_type or "").strip() == "keep_practice":
        return "habit"
    if (goal_type or "").strip() == "monthly_experiment":
        return "exploration"
    return "milestone"


async def migrate_review_goals_6x3(conn: aiosqlite.Connection) -> int:
    """Idempotently add M15K 6x3 parent-child columns and backfill legacy flat review_goals once."""
    rg_cols = await _get_table_columns(conn, "review_goals")
    for col_name, col_def in _GOAL_NEW_COLUMNS:
        if col_name not in rg_cols:
            await conn.execute(f"ALTER TABLE review_goals ADD COLUMN {col_name} {col_def}")
    await conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_review_goals_parent ON review_goals(parent_goal_id)"
    )

    flag_row = await (
        await conn.execute("SELECT value FROM app_settings WHERE key = ?", (_MIGRATION_GOALS_6X3_KEY,))
    ).fetchone()
    if flag_row and str(flag_row["value"]).strip() == "1":
        return 0

    rows = await (
        await conn.execute(
            "SELECT id, category, goal_type, linked_habit_id, status FROM review_goals ORDER BY id ASC"
        )
    ).fetchall()
    updated = 0
    for r in rows:
        domain = _infer_life_domain_from_category(str(r["category"] or ""))
        nature = _infer_goal_nature(str(r["goal_type"] or ""), r["linked_habit_id"])
        prog_cur = 1 if str(r["status"] or "") == "completed" else 0
        await conn.execute(
            "UPDATE review_goals SET life_domain = ?, goal_nature = ?, progress_current = ? WHERE id = ?",
            (domain, nature, prog_cur, int(r["id"])),
        )
        updated += 1

    await conn.execute(
        "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES (?, '1', 0)",
        (_MIGRATION_GOALS_6X3_KEY,),
    )
    return updated

# Kept self-contained inside core/ to strictly honor the AST dependency matrix.
_LEGACY_Q30_TO_A12: dict[str, str] = {
    "Q01": "A01",
    "Q03": "A01",
    "Q04": "A01",
    "Q02": "A02",
    "Q05": "A02",
    "Q06": "A03",
    "Q07": "A03",
    "Q08": "A03",
    "Q09": "A04",
    "Q10": "A04",
    "Q11": "A05",
    "Q12": "A05",
    "Q13": "A05",
    "Q14": "A06",
    "Q15": "A06",
    "Q16": "A07",
    "Q17": "A07",
    "Q20": "A07",
    "Q18": "A08",
    "Q19": "A08",
    "Q21": "A09",
    "Q22": "A09",
    "Q24": "A09",
    "Q23": "A10",
    "Q25": "A10",
    "Q26": "A11",
    "Q27": "A11",
    "Q28": "A12",
    "Q29": "A12",
    "Q30": "A12",
}


async def _get_table_columns(conn: aiosqlite.Connection, table: str) -> set[str]:
    cur = await conn.execute(f"PRAGMA table_info({table})")
    return {str(r["name"]) for r in await cur.fetchall()}


async def migrate_annual_answers_q30_to_a12(conn: aiosqlite.Connection) -> int:
    """Losslessly migrate legacy Q01-Q30 annual_review_answers into A01-A12 exactly once."""
    flag_row = await (
        await conn.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (_MIGRATION_Q30_TO_A12_KEY,),
        )
    ).fetchone()
    if flag_row and str(flag_row["value"]).strip() == "1":
        return 0

    rows = await (
        await conn.execute(
            """
            SELECT id, review_id, question_id, answer_md
            FROM annual_review_answers
            WHERE TRIM(answer_md) != ''
            ORDER BY review_id ASC, question_id ASC
            """
        )
    ).fetchall()

    grouped: dict[tuple[int, str], list[tuple[int, str, str]]] = defaultdict(list)
    for row in rows:
        legacy_qid = str(row["question_id"]).strip().upper()
        target_a = _LEGACY_Q30_TO_A12.get(legacy_qid)
        if not target_a:
            continue
        grouped[(int(row["review_id"]), target_a)].append(
            (int(row["id"]), legacy_qid, str(row["answer_md"]).strip())
        )

    migrated_rows = 0
    for (review_id, target_a), entries in grouped.items():
        if len(entries) == 1:
            merged_chunk = entries[0][2]
        else:
            merged_chunk = "\n\n".join(f"【原 {qid}】{txt}" for _, qid, txt in entries)

        existing = await (
            await conn.execute(
                "SELECT answer_md FROM annual_review_answers WHERE review_id = ? AND question_id = ?",
                (review_id, target_a),
            )
        ).fetchone()
        existing_txt = str(existing["answer_md"] or "").strip() if existing else ""
        final_txt = f"{existing_txt}\n\n{merged_chunk}" if existing_txt else merged_chunk

        await conn.execute(
            """
            INSERT INTO annual_review_answers (review_id, question_id, answer_md, updated_at)
            VALUES (?, ?, ?, datetime('now'))
            ON CONFLICT(review_id, question_id) DO UPDATE SET
                answer_md = excluded.answer_md,
                updated_at = datetime('now')
            """,
            (review_id, target_a, final_txt),
        )
        old_ids = [row_id for row_id, _, _ in entries]
        placeholders = ",".join("?" for _ in old_ids)
        await conn.execute(
            f"DELETE FROM annual_review_answers WHERE id IN ({placeholders})",
            old_ids,
        )
        migrated_rows += len(entries)

    await conn.execute(
        """
        INSERT OR REPLACE INTO app_settings (key, value, is_secret)
        VALUES (?, '1', 0)
        """,
        (_MIGRATION_Q30_TO_A12_KEY,),
    )
    return migrated_rows


async def run_review_migrations(conn: aiosqlite.Connection) -> None:
    """Ensure M15H tables, indexes, monthly_reports columns, and Q30->A12 answer migration exist."""
    await conn.executescript(REVIEWS_SCHEMA_SQL)

    mr_cols = await _get_table_columns(conn, "monthly_reports")
    for col_name, col_def in (
        ("reflection_json", "TEXT NULL"),
        ("persona_id", "INTEGER NULL"),
    ):
        if col_name not in mr_cols:
            await conn.execute(f"ALTER TABLE monthly_reports ADD COLUMN {col_name} {col_def}")

    for idx_sql in (
        "CREATE INDEX IF NOT EXISTS idx_review_goals_year_status ON review_goals(target_year, status)",
        "CREATE INDEX IF NOT EXISTS idx_ext_snapshots_month ON external_asset_snapshots(snapshot_month)",
        "CREATE INDEX IF NOT EXISTS idx_weekly_reviews_week_id ON weekly_reviews(week_id)",
    ):
        await conn.execute(idx_sql)

    await migrate_annual_answers_q30_to_a12(conn)
    await migrate_review_goals_6x3(conn)
    await conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_review_goals_parent ON review_goals(parent_goal_id)"
    )
