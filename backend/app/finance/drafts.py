"""HITL two-phase transaction draft service with Firefly whitelist validation."""

import json
import re
from datetime import date

import aiosqlite

from app.finance.client import FireflyUnavailableError
from app.finance.schemas import (
    AssetAccountOption,
    FinanceOptionsResponse,
    TransactionCreateRequest,
    TransactionDraftConfirmRequest,
    TransactionDraftCreateRequest,
    TransactionDraftResponse,
)
from app.finance.service import (
    _build_firefly_client,
    get_finance_options,
    record_transaction,
)

_CURRENCY_SUFFIX_RE = re.compile(r"\s*[\(（]([A-Za-z]{3})[\)）]\s*$")


def _normalize_account_name(
    raw_name: str,
    accounts: list[AssetAccountOption],
) -> tuple[str, str | None]:
    """Match account name against Firefly assets, stripping trailing currency suffixes like ' (TWD)'."""
    cleaned = raw_name.strip()
    if not cleaned or not accounts:
        return cleaned, None
    for acc in accounts:
        if acc.name == cleaned:
            return acc.name, acc.currency_code.upper() or None
    lowered = cleaned.lower()
    for acc in accounts:
        if acc.name.strip().lower() == lowered:
            return acc.name, acc.currency_code.upper() or None
    match = _CURRENCY_SUFFIX_RE.search(cleaned)
    if match:
        stripped = cleaned[: match.start()].strip().lower()
        suffix_curr = match.group(1).upper()
        for acc in accounts:
            if acc.name.strip().lower() == stripped:
                return acc.name, acc.currency_code.upper() or suffix_curr
    return cleaned, None


async def _load_finance_options_safe(db: aiosqlite.Connection) -> FinanceOptionsResponse | None:
    try:
        return await get_finance_options(db)
    except FireflyUnavailableError:
        return None


async def _validate_against_firefly(
    db: aiosqlite.Connection,
    draft: TransactionDraftResponse,
) -> TransactionDraftResponse:
    """Validate draft source/destination accounts and currency against live Firefly options."""
    if draft.status != "pending":
        return draft
    opts = await _load_finance_options_safe(db)
    if opts is None:
        return draft

    warnings: list[str] = []
    valid_accounts = {a.name for a in opts.accounts}
    valid_currencies = {c.code.upper() for c in opts.currencies}
    valid_categories = set(opts.categories)
    valid_tags = set(opts.tags)

    norm_source, src_curr = _normalize_account_name(draft.source_name, opts.accounts)
    norm_dest, dest_curr = _normalize_account_name(draft.destination_name, opts.accounts)
    inferred_curr = dest_curr if draft.tx_type == "deposit" and dest_curr else src_curr
    norm_currency = draft.currency.strip().upper() or (inferred_curr or "")

    adjusted_category = draft.category
    if valid_categories and draft.category and draft.category not in valid_categories:
        warnings.append(f"分類 '{draft.category}' 不存在於 Firefly，已重設為未分類。")
        adjusted_category = ""

    filtered_tags = [t for t in draft.tags if not valid_tags or t in valid_tags]
    if len(filtered_tags) != len(draft.tags):
        unknown_tags = [t for t in draft.tags if valid_tags and t not in valid_tags]
        warnings.append(f"標籤 {unknown_tags} 不存在於 Firefly，已略過。")

    if valid_currencies and norm_currency not in valid_currencies:
        warnings.append(
            f"幣別 '{norm_currency}' 未在 Firefly 啟用（可用: {', '.join(sorted(valid_currencies))}）。"
        )

    if valid_accounts and norm_source not in valid_accounts and draft.tx_type != "deposit":
        avail = ", ".join(a.name for a in opts.accounts)
        warnings.append(f"扣款帳戶 '{norm_source}' 不存在於 Firefly（可用: {avail}）。")

    if draft.tx_type == "transfer":
        if valid_accounts and norm_dest not in valid_accounts:
            warnings.append(f"轉入資產帳戶 '{norm_dest}' 不存在於 Firefly。")
        if norm_source == norm_dest:
            warnings.append("轉出帳戶與轉入帳戶不可相同。")

    return draft.model_copy(
        update={
            "source_name": norm_source,
            "destination_name": norm_dest,
            "currency": norm_currency,
            "category": adjusted_category,
            "tags": filtered_tags,
            "is_valid": len(warnings) == 0,
            "validation_warnings": warnings,
        }
    )


def _resolve_draft_currency(
    opts: FinanceOptionsResponse | None,
    requested_currency: str | None,
    matched_currency: str | None,
    default_currency: str,
) -> str:
    """Resolve draft currency: inherit asset account currency when empty or unenabled default."""
    cleaned = (requested_currency or "").strip().upper()
    if opts is None:
        return cleaned or default_currency
    valid_currencies = {c.code.upper() for c in opts.currencies}
    should_inherit = not cleaned or (
        cleaned == default_currency.upper()
        and bool(valid_currencies)
        and cleaned not in valid_currencies
    )
    if should_inherit and matched_currency:
        return matched_currency.upper()
    return cleaned or default_currency


async def create_transaction_draft(
    db: aiosqlite.Connection,
    payload: TransactionDraftCreateRequest | TransactionCreateRequest,
) -> TransactionDraftResponse:
    """Create a pending transaction draft in SQLite with abs(amount) tolerance and validation."""
    _, default_currency = await _build_firefly_client(db)
    tx_date = payload.date or date.today().isoformat()
    opts = await _load_finance_options_safe(db)
    accounts = opts.accounts if opts else []
    norm_source, src_curr = _normalize_account_name(payload.source_name, accounts)
    norm_dest, dest_curr = _normalize_account_name(payload.destination_name, accounts)
    matched_curr = dest_curr if payload.tx_type == "deposit" and dest_curr else src_curr
    currency = _resolve_draft_currency(opts, payload.currency, matched_curr, default_currency)
    safe_amount = abs(float(payload.amount))
    tags_list = getattr(payload, "tags", []) or []
    tags_json = json.dumps(tags_list, ensure_ascii=False)

    cursor = await db.execute(
        """
        INSERT INTO transaction_drafts (
            conversation_id, title, amount, currency, tx_type,
            source_name, destination_name, category, tags_json, tx_date, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
        """,
        (
            payload.conversation_id,
            payload.title,
            safe_amount,
            currency,
            payload.tx_type,
            norm_source,
            norm_dest,
            payload.category,
            tags_json,
            tx_date,
        ),
    )
    await db.commit()
    draft_id = cursor.lastrowid or 1
    draft = await get_transaction_draft(db, draft_id)
    assert draft is not None
    return draft


def _row_to_draft(row: aiosqlite.Row) -> TransactionDraftResponse:
    d = dict(row)
    raw_tags = d.pop("tags_json", "[]")
    try:
        d["tags"] = json.loads(raw_tags) if raw_tags else []
    except (json.JSONDecodeError, TypeError, ValueError):
        d["tags"] = []
    return TransactionDraftResponse(**d)


async def get_transaction_draft(db: aiosqlite.Connection, draft_id: int) -> TransactionDraftResponse | None:
    """Fetch a single transaction draft by ID and attach whitelist validation state."""
    row = await (await db.execute("SELECT * FROM transaction_drafts WHERE id = ?", (draft_id,))).fetchone()
    if not row:
        return None
    return await _validate_against_firefly(db, _row_to_draft(row))


async def list_transaction_drafts(
    db: aiosqlite.Connection,
    status_filter: str | None = "pending",
    conversation_id: int | None = None,
) -> list[TransactionDraftResponse]:
    """List transaction drafts filtered by status and optional conversation_id."""
    query = "SELECT * FROM transaction_drafts WHERE 1=1"
    params: list[object] = []
    if status_filter:
        query += " AND status = ?"
        params.append(status_filter)
    if conversation_id is not None:
        query += " AND conversation_id = ?"
        params.append(conversation_id)
    query += " ORDER BY id DESC"
    cursor = await db.execute(query, params)
    rows = await cursor.fetchall()
    drafts = [_row_to_draft(r) for r in rows]
    return [await _validate_against_firefly(db, d) for d in drafts]


async def confirm_transaction_draft(
    db: aiosqlite.Connection,
    draft_id: int,
    overrides: TransactionDraftConfirmRequest | None = None,
) -> TransactionDraftResponse | None:
    """Apply optional user overrides, commit draft to Firefly III, and mark as confirmed."""
    draft = await get_transaction_draft(db, draft_id)
    if not draft:
        return None
    if draft.status != "pending":
        return draft

    patch = overrides.model_dump(exclude_none=True) if overrides else {}
    final_tags = patch.get("tags", draft.tags)
    final_req = TransactionCreateRequest(
        title=patch.get("title", draft.title),
        amount=abs(float(patch.get("amount", draft.amount))),
        currency=str(patch.get("currency", draft.currency)).upper(),
        tx_type=patch.get("tx_type", draft.tx_type),
        source_name=patch.get("source_name", draft.source_name),
        destination_name=patch.get("destination_name", draft.destination_name),
        category=patch.get("category", draft.category),
        tags=final_tags,
        date=patch.get("date", draft.tx_date),
        conversation_id=draft.conversation_id,
    )

    recorded = await record_transaction(db, final_req)
    await db.execute(
        """
        UPDATE transaction_drafts
        SET title = ?, amount = ?, currency = ?, tx_type = ?,
            source_name = ?, destination_name = ?, category = ?, tags_json = ?, tx_date = ?,
            status = 'confirmed', firefly_tx_id = ?, updated_at = datetime('now')
        WHERE id = ?
        """,
        (
            final_req.title,
            final_req.amount,
            final_req.currency,
            final_req.tx_type,
            final_req.source_name,
            final_req.destination_name,
            final_req.category,
            json.dumps(final_tags, ensure_ascii=False),
            recorded.date,
            recorded.id,
            draft_id,
        ),
    )
    await db.commit()
    return await get_transaction_draft(db, draft_id)


async def cancel_transaction_draft(db: aiosqlite.Connection, draft_id: int) -> TransactionDraftResponse | None:
    """Mark a pending transaction draft as cancelled without touching Firefly III."""
    if not await get_transaction_draft(db, draft_id):
        return None
    await db.execute(
        "UPDATE transaction_drafts SET status = 'cancelled', updated_at = datetime('now') WHERE id = ?",
        (draft_id,),
    )
    await db.commit()
    return await get_transaction_draft(db, draft_id)
