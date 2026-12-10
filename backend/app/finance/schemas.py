"""Pydantic v2 schemas for transactions, budgets, and top-4 category summaries."""

from typing import Literal

from pydantic import BaseModel, Field


class TransactionCreateRequest(BaseModel):
    """Payload for POST /api/v1/finance/transactions."""

    title: str = Field(..., min_length=1, max_length=120, description="Transaction description")
    amount: float = Field(..., gt=0, description="Transaction amount (positive number)")
    category: str = Field(default="其他", max_length=64, description="Expense/income category")
    tx_type: Literal["withdrawal", "deposit"] = Field(
        default="withdrawal",
        description="Firefly III transaction type",
    )
    currency: str = Field(default="TWD", max_length=8, description="ISO currency code")
    date: str | None = Field(
        default=None,
        description="Optional ISO date YYYY-MM-DD (defaults to today)",
    )
    source_name: str = Field(default="Cash", description="Source asset account name")
    destination_name: str = Field(default="Expense", description="Destination account name")


class TransactionResponse(BaseModel):
    """Response model after recording a transaction in Firefly III."""

    id: str = Field(..., description="Firefly III transaction ID")
    title: str
    amount: float
    category: str
    tx_type: str
    currency: str
    date: str


class CategorySummaryItem(BaseModel):
    """Single category entry inside top-4 expense breakdown."""

    name: str = Field(..., description="Category name (<= 8 chars recommended for Cubic)")
    amount: float = Field(..., ge=0)
    pct: int = Field(..., ge=0, le=100, description="Integer percentage (0..100)")
    color: str = Field(..., description="CSS hex color code (#RRGGBB)")


class FinanceSummaryResponse(BaseModel):
    """Response model for GET /api/v1/finance/summary."""

    range_type: Literal["today", "month"] = Field(default="month")
    currency: str = Field(default="TWD")
    today_spent: float = Field(default=0.0, ge=0)
    month_spent: float = Field(default=0.0, ge=0)
    month_budget: float = Field(default=0.0, ge=0)
    month_remaining: float = Field(default=0.0)
    top_categories: list[CategorySummaryItem] = Field(
        default_factory=list,
        max_length=4,
        description="Up to 4 categories; 4th aggregates remaining as '其他'",
    )
