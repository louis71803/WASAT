"""Async HTTP client wrapping Firefly III REST API v1 (/api/v1/*) with 422/503 separation."""

from typing import Any

import httpx


class FireflyUnavailableError(Exception):
    """Raised when Firefly III is unconfigured, unreachable, or returns a 5xx/auth error."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class FireflyValidationError(Exception):
    """Raised when Firefly III rejects a payload with HTTP 422 (e.g. invalid currency/account)."""

    def __init__(self, message: str, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


class FireflyClient:
    """Zero-intrusion REST API v1 client for Firefly III."""

    def __init__(self, base_url: str, api_token: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self.api_token = api_token.strip()
        self.timeout = timeout

    def _ensure_configured(self) -> None:
        if not self.base_url or not self.api_token:
            raise FireflyUnavailableError(
                "Firefly III base URL or Personal Access Token (PAT) is not configured."
            )

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_token}",
            "Accept": "application/vnd.api+json",
            "Content-Type": "application/json",
        }

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._ensure_configured()
        url = f"{self.base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.request(
                    method,
                    url,
                    headers=self._headers,
                    params=params,
                    json=json_body,
                )
        except httpx.HTTPError as exc:
            raise FireflyUnavailableError(
                f"Cannot reach Firefly III at {self.base_url}: {exc}"
            ) from exc

        if resp.status_code == 422:
            detail_msg = resp.text
            try:
                err_json = resp.json()
                detail_msg = str(err_json.get("message") or err_json)
            except ValueError:
                pass
            raise FireflyValidationError(
                f"Firefly III validation failed on {path}: {detail_msg}",
                detail=detail_msg,
            )

        if resp.status_code >= 400:
            raise FireflyUnavailableError(
                f"Firefly III API error (HTTP {resp.status_code}) on {path}",
                status_code=503,
            )

        if resp.status_code == 204 or not resp.content:
            return {}
        return resp.json()

    async def get_about(self) -> dict[str, Any]:
        """Call GET /api/v1/about to verify connectivity."""
        return await self._request("GET", "/api/v1/about")

    async def list_asset_accounts(self) -> list[dict[str, Any]]:
        """Call GET /api/v1/accounts?type=asset to fetch user asset accounts."""
        data = await self._request("GET", "/api/v1/accounts", params={"type": "asset"})
        raw_list = data.get("data", [])
        return raw_list if isinstance(raw_list, list) else []

    async def list_currencies(self) -> list[dict[str, Any]]:
        """Call GET /api/v1/currencies to fetch enabled currencies."""
        data = await self._request("GET", "/api/v1/currencies")
        raw_list = data.get("data", [])
        return raw_list if isinstance(raw_list, list) else []

    async def list_categories(self) -> list[dict[str, Any]]:
        """Call GET /api/v1/categories to fetch existing categories."""
        data = await self._request("GET", "/api/v1/categories")
        raw_list = data.get("data", [])
        return raw_list if isinstance(raw_list, list) else []

    async def create_transaction(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Call POST /api/v1/transactions to record an expense, deposit, or transfer."""
        return await self._request("POST", "/api/v1/transactions", json_body=payload)

    async def delete_transaction(self, tx_id: str) -> None:
        """Call DELETE /api/v1/transactions/{id} to remove a mistaken transaction."""
        await self._request("DELETE", f"/api/v1/transactions/{tx_id}")

    async def list_transactions(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        tx_type: str | None = "withdrawal",
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Call GET /api/v1/transactions with optional date range, type, and limit."""
        params: dict[str, Any] = {}
        if start_date:
            params["start"] = start_date
        if end_date:
            params["end"] = end_date
        if tx_type:
            params["type"] = tx_type
        if limit is not None:
            params["limit"] = limit
        data = await self._request("GET", "/api/v1/transactions", params=params)
        raw_list = data.get("data", [])
        return raw_list if isinstance(raw_list, list) else []

    async def list_available_budgets(self, start_date: str, end_date: str) -> list[dict[str, Any]]:
        """Call GET /api/v1/available-budgets for monthly budget limits."""
        data = await self._request(
            "GET",
            "/api/v1/available-budgets",
            params={"start": start_date, "end": end_date},
        )
        raw_list = data.get("data", [])
        return raw_list if isinstance(raw_list, list) else []
