"""Pydantic v2 schemas for FX rates, consolidated Firefly reports, and multi-account investments."""

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class FxRatesResponse(BaseModel):
    """Cached and manually overridden exchange rates referenced to user's base currency."""

    base_currency: str = "TWD"
    rates_to_base: dict[str, str] = Field(
        default_factory=dict,
        description="Display mapping: 1 <CURRENCY> = X <base_currency>",
    )
    manual_overrides: dict[str, str] = Field(default_factory=dict)
    fetched_at: str | None = None
    source: str = "none"
    is_stale: bool = False
    fx_basis: Literal["spot_latest"] = "spot_latest"


class FxManualRatesUpdate(BaseModel):
    """Manual fixed reference rate overrides (1 FOREIGN = X BASE)."""

    manual_overrides: dict[str, str | float | None] = Field(default_factory=dict)


class FireflyAccountPreview(BaseModel):
    """Preview of a Firefly III account as of a specific month-end for investment binding."""

    id: str
    name: str
    currency_code: str
    account_type: Literal["asset", "expense"] = "asset"
    current_balance: float
    include_net_worth: bool = False
    as_of_date: str


class InvestmentAccountCreate(BaseModel):
    """Payload to register an external investment account (optionally linked to Firefly)."""

    name: str = Field(..., min_length=1, max_length=80)
    currency: str = Field(default="TWD", min_length=3, max_length=8)
    firefly_account_id: str | None = None
    firefly_account_name: str | None = None
    firefly_account_type: Literal["asset", "expense", "none"] = "none"
    included_in_firefly_net_worth: bool = False

    @field_validator("currency", mode="before")
    @classmethod
    def _upper_currency(cls, value: str) -> str:
        return str(value or "TWD").strip().upper()


class InvestmentAccountUpdate(BaseModel):
    """Partial update payload for an investment account."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    firefly_account_id: str | None = None
    firefly_account_name: str | None = None
    firefly_account_type: Literal["asset", "expense", "none"] | None = None
    included_in_firefly_net_worth: bool | None = None
    is_active: bool | None = None

    @field_validator("currency", mode="before")
    @classmethod
    def _upper_currency(cls, value: str | None) -> str | None:
        return str(value).strip().upper() if value is not None else None


class InvestmentAccountResponse(BaseModel):
    """Persisted multi-account investment configuration."""

    id: int
    name: str
    currency: str
    firefly_account_id: str | None = None
    firefly_account_name: str | None = None
    firefly_account_type: Literal["asset", "expense", "none"] = "none"
    included_in_firefly_net_worth: bool = False
    is_active: bool = True
    created_at: str
    updated_at: str


class AssetSnapshotUpsert(BaseModel):
    """Upsert monthly market value snapshot for an investment account."""

    account_id: int = Field(..., ge=1)
    snapshot_month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    market_value: str | float
    cost_basis_override: str | float | None = None
    note: str = Field(default="", max_length=300)


class AssetSnapshotResponse(BaseModel):
    """Persisted monthly investment market value snapshot."""

    id: int
    account_id: int
    snapshot_month: str
    market_value: str
    cost_basis_override: str | None = None
    note: str = ""
    updated_at: str


class InvestmentAccountValuation(BaseModel):
    """Deterministic Decimal-computed valuation for one investment account in a month."""

    account_id: int
    name: str
    currency: str
    firefly_account_type: str
    included_in_firefly_net_worth: bool
    snapshot_status: Literal["exact", "carried_forward", "missing"]
    snapshot_month_used: str | None = None
    market_value: float | None = None
    cost_basis_firefly: float | None = None
    cost_basis_effective: float | None = None
    unrealized_pnl: float | None = None
    roi_pct: float | None = None
    net_worth_delta_native: float = 0.0
    net_worth_delta_base: float | None = None
    market_value_base: float | None = None


class MonthlyTrendPoint(BaseModel):
    """Single month point for income/expense & net worth charts."""

    month: str
    income_base: float = 0.0
    spent_base: float = 0.0
    net_savings_base: float = 0.0
    savings_rate_pct: float | None = None
    firefly_net_worth_base: float = 0.0
    total_net_worth_base: float = 0.0
    investment_delta_base: float = 0.0
    by_currency: dict[str, dict[str, float]] = Field(default_factory=dict)
    unconverted_currencies: list[str] = Field(default_factory=list)


class ConsolidatedFinanceOverview(BaseModel):
    """Base-currency consolidated summary alongside FX reference metadata."""

    base_currency: str = "TWD"
    total_spent_base: float = 0.0
    total_income_base: float = 0.0
    net_savings_base: float = 0.0
    savings_rate_pct: float | None = None
    firefly_net_worth_base: float = 0.0
    total_net_worth_base: float = 0.0
    investment_delta_base: float = 0.0
    fx_reference_rates: dict[str, float] = Field(default_factory=dict)
    fx_fetched_at: str | None = None
    fx_is_stale: bool = False
    fx_basis: str = "spot_latest"
    unconverted_currencies: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
