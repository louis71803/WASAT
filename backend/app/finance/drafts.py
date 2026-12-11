"""HITL two-phase transaction draft service (pending -> confirmed/cancelled)."""

from datetime import date

import aiosqlite

from app.finance.schemas import (
    TransactionCreateRequest,
    TransactionDraftConfirmRequest,
    TransactionDraftResponse,
)
from app.finance.service import _build_firefly_client, record_transaction


async def create_transaction_draft(
    db: aiosqlite.Connection,
    payload: TransactionCreateRequest,
) -> TransactionDraftResponse:
    """Create a pending transaction draft in SQLite without writing to Firefly III yet."""
    _, default_currency = await _build_firefly_client(db)
    tx_date = payload.date or date.today().isoformat()
    currency = (payload.currency or default_currency).strip().upper()
    cursor = await db.execute(
        """
        INSERT INTO transaction_drafts (
            conversation_id, title, amount, currency, tx_type,
            source_name, destination_name, category, tx_date, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
        """,
        (
            payload.conversation_id,
            payload.title,
            payload.amount,
            currency,
            payload.tx_type,
            payload.source_name,
            payload.destination_name,
            payload.category,
            tx_date,
        ),
    )
    await db.commit()
    draft_id = cursor.lastrowid or 1
    draft = await get_transaction_draft(db, draft_id)
    assert draft is not None
    return draft


async def get_transaction_draft(
    db: aiosqlite.Connection,
    draft_id: int,
) -> TransactionDraftResponse | None:
    """Fetch a single transaction draft by ID."""
    cursor = await db.execute("SELECT * FROM transaction_drafts WHERE id = ?", (draft_id,))
    row = await cursor.fetchone()
    return TransactionDraftResponse(**dict(row)) if row else None


async def list_transaction_drafts(
    db: aiosqlite.Connection,
    status_filter: str | None = "pending",
) -> list[TransactionDraftResponse]:
    """List transaction drafts filtered by status."""
    if status_filter:
        cursor = await db.execute(
            "SELECT * FROM transaction_drafts WHERE status = ? ORDER BY id DESC",
            (status_filter,),
        )
    else:
        cursor = await db.execute("SELECT * FROM transaction_drafts ORDER BY id DESC")
    rows = await cursor.fetchall()
    return [TransactionDraftResponse(**dict(r)) for r in rows]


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
    final_req = TransactionCreateRequest(
        title=patch.get("title", draft.title),
        amount=patch.get("amount", draft.amount),
        currency=str(patch.get("currency", draft.currency)).upper(),
        tx_type=patch.get("tx_type", draft.tx_type),
        source_name=patch.get("source_name", draft.source_name),
        destination_name=patch.get("destination_name", draft.destination_name),
        category=patch.get("category", draft.category),
        date=patch.get("date", draft.tx_date),
        conversation_id=draft.conversation_id,
    )

    recorded = await record_transaction(db, final_req)
    await db.execute(
        """
        UPDATE transaction_drafts
        SET title = ?, amount = ?, currency = ?, tx_type = ?,
            source_name = ?, destination_name = ?, category = ?, tx_date = ?,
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
            recorded.date,
            recorded.id,
            draft_id,
        ),
    )
    await db.commit()
    return await get_transaction_draft(db, draft_id)


async def cancel_transaction_draft(
    db: aiosqlite.Connection,
    draft_id: int,
) -> TransactionDraftResponse | None:
    """Mark a pending transaction draft as cancelled without touching Firefly III."""
    draft = await get_transaction_draft(db, draft_id)
    if not draft:
        return None
    await db.execute(
        """
        UPDATE transaction_drafts
        SET status = 'cancelled', updated_at = datetime('now')
        WHERE id = ?
        """,
        (draft_id,),
    )
    await db.commit()
    return await get_transaction_draft(db, draft_id)
