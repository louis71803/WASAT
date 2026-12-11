"""Shared Pydantic v2 response models for health checks, errors, and pagination."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class HealthResponse(BaseModel):
    """Health check response schema for GET /api/v1/health."""

    status: str = Field(default="ok", description="Overall service status")
    service: str = Field(default="W.A.S.A.T.", description="Service name")
    version: str = Field(default="0.1.0", description="Backend version")
    env: str = Field(default="development", description="Active runtime environment")
    environment: str = Field(default="development", description="Runtime environment (alias)")
    firefly_target: str = Field(
        default="",
        description="Sanitized Firefly III host:port target (no tokens)",
    )
    firefly_configured: bool = Field(
        default=False,
        description="Whether Firefly III API token is configured",
    )
    connected_terminals: int = Field(
        default=0,
        ge=0,
        description="Number of connected Cubic terminals (Virtual + Hardware)",
    )


class ErrorResponse(BaseModel):
    """Standardized error response schema."""

    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error description")
    detail: str | None = Field(default=None, description="Optional diagnostic details")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response wrapper."""

    items: list[T]
    total: int = Field(..., ge=0)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1)
