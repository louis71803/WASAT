"""Helper utilities for transaction draft normalization, expiry filtering, and superseding."""

import json
import re
from datetime import UTC, datetime, timedelta

import aiosqlite

from app.finance.schemas import (
    AssetAccountOption,
    FinanceOptionsResponse,
    TransactionDraftResponse,
)

_CURRENCY_SUFFIX_RE = re.compile(r"\s*[\(（]([A-Za-z]{3})[\)）]\s*$")
DRAFT_PENDING_MAX_AGE_HOURS = 24


def normalize_account_name(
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


def resolve_draft_currency(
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


def row_to_draft(row: aiosqlite.Row) -> TransactionDraftResponse:
    """Convert a SQLite row into TransactionDraftResponse with decoded tags."""
    d = dict(row)
    raw_tags = d.pop("tags_json", "[]")
    try:
        d["tags"] = json.loads(raw_tags) if raw_tags else []
    except (json.JSONDecodeError, TypeError, ValueError):
        d["tags"] = []
    return TransactionDraftResponse(**d)


def is_draft_expired(
    created_at: str | None,
    *,
    max_age_hours: int = DRAFT_PENDING_MAX_AGE_HOURS,
    now_utc: datetime | None = None,
) -> bool:
    """Return True if a pending draft timestamp is older than max_age_hours."""
    raw = (created_at or "").strip()
    if not raw:
        return False
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return False
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    ref = now_utc or datetime.now(UTC)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=UTC)
    return (ref - dt.astimezone(UTC)) > timedelta(hours=max_age_hours)


def validate_draft_with_options(
    draft: TransactionDraftResponse,
    opts: FinanceOptionsResponse | None,
) -> TransactionDraftResponse:
    """Validate a pending draft against pre-loaded Firefly whitelist options."""
    if draft.status != "pending" or opts is None:
        return draft

    warnings: list[str] = []
    valid_accounts = {a.name for a in opts.accounts}
    valid_currencies = {c.code.upper() for c in opts.currencies}
    valid_categories = set(opts.categories)
    valid_tags = set(opts.tags)

    norm_source, src_curr = normalize_account_name(draft.source_name, opts.accounts)
    norm_dest, dest_curr = normalize_account_name(draft.destination_name, opts.accounts)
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


async def cancel_superseded_pending_drafts(
    db: aiosqlite.Connection,
    *,
    conversation_id: int | None,
    title: str,
    amount: float,
    opts: FinanceOptionsResponse | None,
) -> int:
    """Cancel prior pending drafts in the same conversation that are duplicate or invalid."""
    if conversation_id is None:
        return 0
    cursor = await db.execute(
        "SELECT * FROM transaction_drafts WHERE conversation_id = ? AND status = 'pending'",
        (conversation_id,),
    )
    rows = await cursor.fetchall()
    if not rows:
        return 0

    norm_title = title.strip().lower()
    cancel_ids: list[int] = []
    for row in rows:
        existing = validate_draft_with_options(row_to_draft(row), opts)
        same_item = existing.title.strip().lower() == norm_title and abs(existing.amount - amount) < 1e-6
        if same_item or not existing.is_valid:
            cancel_ids.append(existing.id)

    if not cancel_ids:
        return 0

    placeholders = ",".join("?" for _ in cancel_ids)
    await db.execute(
        f"UPDATE transaction_drafts SET status = 'cancelled', updated_at = datetime('now') WHERE id IN ({placeholders})",
        cancel_ids,
    )
    return len(cancel_ids)
