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


class FireflyNotFoundError(Exception):
    """Raised when a requested Firefly III resource (e.g. transaction ID) returns HTTP 404."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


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

        if resp.status_code == 404:
            raise FireflyNotFoundError(f"Firefly III resource not found on {path}")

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
        """Call GET /api/v1/categories to fetch all existing categories across all pages."""
        page = 1
        all_items: list[dict[str, Any]] = []
        while True:
            data = await self._request("GET", "/api/v1/categories", params={"page": page})
            raw_list = data.get("data", [])
            if isinstance(raw_list, list):
                all_items.extend(raw_list)
            meta = data.get("meta", {}).get("pagination", {})
            total_pages = int(meta.get("total_pages", 1))
            if page >= total_pages or not raw_list:
                break
            page += 1
        return all_items

    async def list_tags(self) -> list[str]:
        """Call GET /api/v1/tags to fetch all existing active tag names across all pages."""
        page = 1
        all_tags: list[str] = []
        while True:
            data = await self._request("GET", "/api/v1/tags", params={"page": page})
            raw_list = data.get("data", [])
            if isinstance(raw_list, list):
                for item in raw_list:
                    tag_str = str(item.get("attributes", {}).get("tag", "")).strip()
                    if tag_str:
                        all_tags.append(tag_str)
            meta = data.get("meta", {}).get("pagination", {})
            total_pages = int(meta.get("total_pages", 1))
            if page >= total_pages or not raw_list:
                break
            page += 1
        return all_tags

    async def create_transaction(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Call POST /api/v1/transactions with optional destination/source omission for Cash accounts."""
        clean_payload = dict(payload)
        tx_list = clean_payload.get("transactions")
        if isinstance(tx_list, list) and len(tx_list) > 0:
            cleaned_splits: list[dict[str, Any]] = []
            for split in tx_list:
                sp = dict(split)
                tx_type = str(sp.get("type", "withdrawal")).lower()
                dest = str(sp.get("destination_name") or "").strip()
                src = str(sp.get("source_name") or "").strip()

                # For withdrawal: omit destination_name if empty or cash account placeholder
                if tx_type == "withdrawal" and (not dest or dest.lower() in ("cash account", "(cash account)")):
                    sp.pop("destination_name", None)

                # For deposit: omit source_name if empty or cash account placeholder
                if tx_type == "deposit" and (not src or src.lower() in ("cash account", "(cash account)")):
                    sp.pop("source_name", None)

                # For tags: omit if empty
                tags = sp.get("tags")
                if tags is not None and (not isinstance(tags, list) or len(tags) == 0):
                    sp.pop("tags", None)

                cleaned_splits.append(sp)
            clean_payload["transactions"] = cleaned_splits

        return await self._request("POST", "/api/v1/transactions", json_body=clean_payload)

    async def get_transaction(self, tx_id: str) -> dict[str, Any]:
        """Call GET /api/v1/transactions/{id} to fetch full transaction group details."""
        clean_id = str(tx_id).strip()
        if not clean_id:
            raise FireflyValidationError("Transaction ID cannot be empty.")
        return await self._request("GET", f"/api/v1/transactions/{clean_id}")

    async def update_transaction(self, tx_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        """Fetch existing split via GET, merge non-None updates safely, and PUT /api/v1/transactions/{id}."""
        clean_id = str(tx_id).strip()
        existing = await self.get_transaction(clean_id)
        splits = existing.get("data", {}).get("attributes", {}).get("transactions", [])
        if not isinstance(splits, list) or not splits:
            raise FireflyValidationError(f"Transaction {clean_id} has no editable splits.")

        first = splits[0]
        preserve_keys = (
            "transaction_journal_id",
            "type",
            "date",
            "amount",
            "description",
            "source_name",
            "destination_name",
            "category_name",
            "tags",
            "currency_code",
            "notes",
        )
        merged: dict[str, Any] = {k: first[k] for k in preserve_keys if k in first and first[k] is not None}
        for key, val in updates.items():
            if val is not None:
                merged[key] = val

        tx_type = str(merged.get("type", "withdrawal")).lower()
        dest = str(merged.get("destination_name") or "").strip()
        src = str(merged.get("source_name") or "").strip()
        if tx_type == "withdrawal" and (not dest or dest.lower() in ("cash account", "(cash account)")):
            merged.pop("destination_name", None)
        if tx_type == "deposit" and (not src or src.lower() in ("cash account", "(cash account)")):
            merged.pop("source_name", None)

        payload = {
            "apply_rules": False,
            "fire_webhooks": True,
            "transactions": [merged],
        }
        return await self._request("PUT", f"/api/v1/transactions/{clean_id}", json_body=payload)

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
