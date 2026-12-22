"""Pydantic v2 schemas for transactions, drafts, multi-currency options, and recent list."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class AssetAccountOption(BaseModel):
    """Active Firefly III asset account with its default currency."""

    id: str
    name: str
    currency_code: str = "TWD"
    currency_symbol: str = "$"
    current_balance: float = 0.0


class CurrencyOption(BaseModel):
    """Enabled currency in Firefly III."""

    code: str
    name: str
    symbol: str = "$"


class FinanceOptionsResponse(BaseModel):
    """Response model for GET /api/v1/finance/options."""

    default_currency: str = "TWD"
    accounts: list[AssetAccountOption] = Field(default_factory=list)
    currencies: list[CurrencyOption] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class TransactionCreateRequest(BaseModel):
    """Payload for POST /api/v1/finance/transactions (withdrawal, deposit, or transfer)."""

    title: str = Field(..., min_length=1, max_length=120, description="Transaction description")
    amount: float = Field(..., gt=0, description="Transaction amount (positive number)")
    category: str = Field(default="其他", max_length=64, description="Expense/income category")
    tx_type: Literal["withdrawal", "deposit", "transfer"] = Field(
        default="withdrawal",
        description="Firefly III transaction type",
    )
    currency: str = Field(default="", max_length=8, description="ISO currency code (leave empty to inherit from account)")
    date: str | None = Field(
        default=None,
        description="Optional ISO date YYYY-MM-DD (defaults to today)",
    )
    source_name: str = Field(default="Cash", description="Source asset account name")
    destination_name: str = Field(default="", description="Destination account name")
    tags: list[str] = Field(default_factory=list, description="Optional Firefly tag names")
    conversation_id: int | None = Field(
        default=None,
        description="Optional originating conversation ID for HITL draft",
    )


class TransactionDraftCreateRequest(TransactionCreateRequest):
    """Payload for HITL draft creation with abs(amount) negative-number tolerance."""

    amount: float = Field(..., description="Amount (negative values coerced to positive abs)")

    @field_validator("amount", mode="before")
    @classmethod
    def coerce_positive_amount(cls, value: float) -> float:
        num = abs(float(value))
        if num <= 0:
            raise ValueError("Transaction amount must be non-zero.")
        return num


class TransactionResponse(BaseModel):
    """Response model after recording or updating a transaction in Firefly III."""

    id: str = Field(..., description="Firefly III transaction ID")
    title: str
    amount: float
    category: str
    tx_type: str
    currency: str
    date: str
    source_name: str = "Cash"
    destination_name: str = ""
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None


class TransactionUpdateRequest(BaseModel):
    """Partial update payload for PATCH /api/v1/finance/transactions/{tx_id}."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount: float | None = Field(default=None, gt=0)
    category: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = None
    source_name: str | None = None
    destination_name: str | None = None
    tx_date: str | None = None
    notes: str | None = None


class RecentTransactionItem(BaseModel):
    """Summary entry for GET /api/v1/finance/transactions/recent."""

    id: str
    title: str
    amount: float
    currency: str
    tx_type: str
    category: str
    source_name: str
    destination_name: str
    tags: list[str] = Field(default_factory=list)
    date: str


class TransactionDraftConfirmRequest(BaseModel):
    """Optional overrides when confirming a pending transaction draft (HITL Step 2)."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount: float | None = Field(default=None, gt=0)
    currency: str | None = Field(default=None, max_length=8)
    tx_type: Literal["withdrawal", "deposit", "transfer"] | None = None
    source_name: str | None = None
    destination_name: str | None = None
    category: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = None
    date: str | None = None


class TransactionDraftResponse(BaseModel):
    """Response model for a HITL transaction draft with whitelist validation state."""

    id: int
    conversation_id: int | None = None
    title: str
    amount: float
    currency: str
    tx_type: Literal["withdrawal", "deposit", "transfer"]
    source_name: str
    destination_name: str
    category: str
    tags: list[str] = Field(default_factory=list)
    tx_date: str
    status: Literal["pending", "confirmed", "cancelled"]
    firefly_tx_id: str | None = None
    is_valid: bool = True
    validation_warnings: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class CategorySummaryItem(BaseModel):
    """Single category entry inside top-4 expense breakdown."""

    name: str = Field(..., description="Category name (<= 8 chars recommended for Cubic)")
    amount: float = Field(..., ge=0)
    pct: int = Field(..., ge=0, le=100, description="Integer percentage (0..100)")
    color: str = Field(..., description="CSS hex color code (#RRGGBB)")


class DailySpendPoint(BaseModel):
    """Single calendar day point inside the monthly daily & cumulative spend series."""

    date: str = Field(..., description="ISO calendar date YYYY-MM-DD")
    day: int = Field(..., ge=1, le=31)
    daily_spent: float = Field(default=0.0, ge=0)
    cumulative_spent: float | None = Field(
        default=None,
        description="Running month-to-date total; None for future dates after today",
    )
    tx_count: int = Field(default=0, ge=0)
    is_future: bool = Field(default=False)


class FinanceSummaryResponse(BaseModel):
    """Response model for GET /api/v1/finance/summary."""

    range_type: Literal["today", "month"] = Field(default="month")
    currency: str = Field(default="TWD")
    available_currencies: list[str] = Field(
        default_factory=list,
        description="All currencies observed in accounts/transactions",
    )
    today_spent: float = Field(default=0.0, ge=0)
    month_spent: float = Field(default=0.0, ge=0)
    month_budget: float = Field(default=0.0, ge=0)
    month_remaining: float = Field(default=0.0)
    top_categories: list[CategorySummaryItem] = Field(
        default_factory=list,
        max_length=4,
        description="Up to 4 categories; 4th aggregates remaining as '其他'",
    )
    daily_series: list[DailySpendPoint] = Field(
        default_factory=list,
        description="Full-month daily & cumulative spending series in user timezone",
    )
