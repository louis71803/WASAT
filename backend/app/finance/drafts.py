"""HITL two-phase transaction draft service with Firefly whitelist validation."""

import json
from datetime import date

import aiosqlite

from app.finance.client import FireflyUnavailableError
from app.finance.draft_helpers import (
    cancel_superseded_pending_drafts,
    is_draft_expired,
    normalize_account_name,
    resolve_draft_currency,
    row_to_draft,
    validate_draft_with_options,
)
from app.finance.schemas import (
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

# Compatibility aliases for existing tests/callers
_normalize_account_name = normalize_account_name
_resolve_draft_currency = resolve_draft_currency
_row_to_draft = row_to_draft


async def _load_finance_options_safe(db: aiosqlite.Connection) -> FinanceOptionsResponse | None:
    try:
        return await get_finance_options(db)
    except FireflyUnavailableError:
        return None


async def _validate_against_firefly(
    db: aiosqlite.Connection,
    draft: TransactionDraftResponse,
    opts: FinanceOptionsResponse | None = None,
) -> TransactionDraftResponse:
    """Validate draft source/destination accounts and currency against live Firefly options."""
    if draft.status != "pending":
        return draft
    resolved_opts = opts if opts is not None else await _load_finance_options_safe(db)
    return validate_draft_with_options(draft, resolved_opts)


async def create_transaction_draft(
    db: aiosqlite.Connection,
    payload: TransactionDraftCreateRequest | TransactionCreateRequest,
) -> TransactionDraftResponse:
    """Create a pending draft in SQLite, cancelling duplicate or invalid prior drafts in same thread."""
    _, default_currency = await _build_firefly_client(db)
    tx_date = payload.date or date.today().isoformat()
    opts = await _load_finance_options_safe(db)
    accounts = opts.accounts if opts else []
    norm_source, src_curr = normalize_account_name(payload.source_name, accounts)
    norm_dest, dest_curr = normalize_account_name(payload.destination_name, accounts)
    matched_curr = dest_curr if payload.tx_type == "deposit" and dest_curr else src_curr
    currency = resolve_draft_currency(opts, payload.currency, matched_curr, default_currency)
    safe_amount = abs(float(payload.amount))
    tags_list = getattr(payload, "tags", []) or []
    tags_json = json.dumps(tags_list, ensure_ascii=False)

    await cancel_superseded_pending_drafts(
        db,
        conversation_id=payload.conversation_id,
        title=payload.title,
        amount=safe_amount,
        opts=opts,
    )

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


async def get_transaction_draft(db: aiosqlite.Connection, draft_id: int) -> TransactionDraftResponse | None:
    """Fetch a single transaction draft by ID and attach whitelist validation state."""
    row = await (await db.execute("SELECT * FROM transaction_drafts WHERE id = ?", (draft_id,))).fetchone()
    if not row:
        return None
    return await _validate_against_firefly(db, row_to_draft(row))


async def list_transaction_drafts(
    db: aiosqlite.Connection,
    status_filter: str | None = "pending",
    conversation_id: int | None = None,
) -> list[TransactionDraftResponse]:
    """List drafts by status/conversation; pending queries skip archived threads and >24h stale drafts."""
    query = """
        SELECT td.*
        FROM transaction_drafts td
        LEFT JOIN conversations c ON td.conversation_id = c.id
        WHERE 1=1
    """
    params: list[object] = []
    if status_filter:
        query += " AND td.status = ?"
        params.append(status_filter)
    if status_filter == "pending":
        query += " AND (td.conversation_id IS NULL OR c.is_archived IS NULL OR c.is_archived = 0)"
    if conversation_id is not None:
        query += " AND td.conversation_id = ?"
        params.append(conversation_id)
    query += " ORDER BY td.id DESC"
    cursor = await db.execute(query, params)
    rows = await cursor.fetchall()
    drafts = [row_to_draft(r) for r in rows]
    if status_filter == "pending":
        drafts = [d for d in drafts if not is_draft_expired(d.created_at)]
    if not drafts:
        return []
    opts = await _load_finance_options_safe(db)
    return [validate_draft_with_options(d, opts) for d in drafts]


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
