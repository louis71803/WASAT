"""Regression tests for Milestone 13A.1 hotfix (BUG-010 & BUG-011)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import aiosqlite
import pytest
from app.agent.persona import build_system_prompt
from app.agent.tools import dispatch_agent_tool
from app.core.schema_ddl import SCHEMA_SQL
from app.finance.drafts import _normalize_account_name, create_transaction_draft
from app.finance.schemas import (
    AssetAccountOption,
    CurrencyOption,
    FinanceOptionsResponse,
    TransactionDraftCreateRequest,
)


@asynccontextmanager
async def _open_memory_db() -> AsyncIterator[aiosqlite.Connection]:
    """Create an isolated in-memory SQLite database initialized with W.A.S.A.T. schema."""
    async with aiosqlite.connect(":memory:") as db:
        db.row_factory = aiosqlite.Row
        await db.executescript(SCHEMA_SQL)
        await db.commit()
        yield db


def _mock_firefly_options() -> FinanceOptionsResponse:
    return FinanceOptionsResponse(
        default_currency="TWD",
        accounts=[
            AssetAccountOption(
                id="1",
                name="Cash wallet",
                currency_code="TWD",
                currency_symbol="NT$",
                current_balance=5000.0,
            ),
            AssetAccountOption(
                id="2",
                name="Test Bank",
                currency_code="USD",
                currency_symbol="$",
                current_balance=1200.0,
            ),
        ],
        currencies=[
            CurrencyOption(code="TWD", name="New Taiwan Dollar", symbol="NT$"),
            CurrencyOption(code="USD", name="US Dollar", symbol="$"),
        ],
        categories=["運動", "餐飲"],
        tags=["羽球"],
    )


def test_bug010_normalize_account_name_helper() -> None:
    """Verify exact match, suffix stripping (case-insensitive), and unknown account fallback."""
    accounts = _mock_firefly_options().accounts
    assert _normalize_account_name("Cash wallet", accounts) == ("Cash wallet", "TWD")
    assert _normalize_account_name("Cash wallet (TWD)", accounts) == ("Cash wallet", "TWD")
    assert _normalize_account_name("cash wallet (twd)", accounts) == ("Cash wallet", "TWD")
    assert _normalize_account_name("Test Bank (USD)", accounts) == ("Test Bank", "USD")
    assert _normalize_account_name("Ghost Bank (TWD)", accounts) == ("Ghost Bank (TWD)", None)


@pytest.mark.asyncio
async def test_bug010_create_draft_normalizes_source_currency_suffix() -> None:
    """BUG-010: source_name='Cash wallet (TWD)' with empty currency normalizes cleanly without warnings."""
    mock_opts = _mock_firefly_options()
    async with _open_memory_db() as db:
        with patch("app.finance.drafts.get_finance_options", AsyncMock(return_value=mock_opts)):
            draft = await create_transaction_draft(
                db,
                TransactionDraftCreateRequest(
                    title="中愛羽球館：打球費",
                    amount=120.0,
                    currency="",
                    source_name="Cash wallet (TWD)",
                    category="運動",
                    tags=["羽球"],
                ),
            )
            assert draft.source_name == "Cash wallet"
            assert draft.currency == "TWD"
            assert draft.is_valid is True
            assert draft.validation_warnings == []

            cur = await db.execute(
                "SELECT source_name, currency FROM transaction_drafts WHERE id = ?",
                (draft.id,),
            )
            row = await cur.fetchone()
            assert row is not None
            assert row["source_name"] == "Cash wallet"
            assert row["currency"] == "TWD"


@pytest.mark.asyncio
async def test_bug010_create_draft_normalizes_transfer_destination_suffix() -> None:
    """BUG-010: transfer destination_name='Test Bank (USD)' also normalizes cleanly without warnings."""
    mock_opts = _mock_firefly_options()
    async with _open_memory_db() as db:
        with patch("app.finance.drafts.get_finance_options", AsyncMock(return_value=mock_opts)):
            draft = await create_transaction_draft(
                db,
                TransactionDraftCreateRequest(
                    title="外幣轉帳",
                    amount=3000.0,
                    currency="",
                    tx_type="transfer",
                    source_name="Cash wallet (TWD)",
                    destination_name="Test Bank (USD)",
                    category="",
                ),
            )
            assert draft.source_name == "Cash wallet"
            assert draft.destination_name == "Test Bank"
            assert draft.currency == "TWD"
            assert draft.is_valid is True
            assert draft.validation_warnings == []


@pytest.mark.asyncio
async def test_bug010_nonexistent_account_stays_invalid_and_channel_neutral() -> None:
    """BUG-010: unknown account 'Ghost Bank (TWD)' still triggers whitelist lock with channel-neutral prompt."""
    mock_opts = _mock_firefly_options()
    async with _open_memory_db() as db:
        with patch("app.finance.drafts.get_finance_options", AsyncMock(return_value=mock_opts)):
            draft = await create_transaction_draft(
                db,
                TransactionDraftCreateRequest(
                    title="幽靈扣款",
                    amount=50.0,
                    currency="",
                    source_name="Ghost Bank (TWD)",
                    category="",
                ),
            )
            assert draft.is_valid is False
            assert len(draft.validation_warnings) >= 1
            assert "Ghost Bank (TWD)" in draft.validation_warnings[0]

            outcome = await dispatch_agent_tool(
                db,
                "propose_transaction",
                {
                    "title": "幽靈扣款",
                    "amount": 50.0,
                    "currency": "",
                    "source_name": "Ghost Bank (TWD)",
                    "category": "",
                },
            )
            assert outcome.next_prompt is not None
            assert "下拉選單" not in outcome.next_prompt
            assert "網頁確認卡" in outcome.next_prompt
            assert "直接回覆" in outcome.next_prompt


@pytest.mark.asyncio
async def test_bug010_and_bug011_system_prompt_format_and_guardrails() -> None:
    """BUG-010 & BUG-011: prompt separates account/currency clearly and includes temporal & anti-echo rules."""
    mock_opts = _mock_firefly_options()
    fixed_utc = datetime(2026, 12, 16, 13, 7, 0, tzinfo=UTC)
    async with _open_memory_db() as db:
        with patch("app.agent.persona.get_finance_options", AsyncMock(return_value=mock_opts)):
            prompt = await build_system_prompt(db, now_utc=fixed_utc)

    assert '"Cash wallet" [currency: TWD]' in prompt
    assert '"Test Bank" [currency: USD]' in prompt
    assert "Cash wallet (TWD)" not in prompt
    assert "propose_transaction" in prompt
    assert "純帳戶名稱" in prompt
    assert "時間核對鐵律" in prompt
    assert "防複讀鐵律" in prompt
    assert "2026-12-16T21:07:00+08:00" in prompt
