"""Read-only Firefly III reporting endpoints (/summary/basic, /insight/expense/*, dated /accounts)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.finance.client import (
    FireflyClient,
    FireflyNotFoundError,
    FireflyUnavailableError,
    FireflyValidationError,
)


def _to_decimal(raw: Any, default: Decimal = Decimal(0)) -> Decimal:
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, ValueError, TypeError, AttributeError):
        return default


async def _get_json(
    ff: FireflyClient,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> Any:
    """Perform a read-only GET against Firefly III, reusing a shared AsyncClient when provided."""
    ff._ensure_configured()
    url = f"{ff.base_url}{path}"
    try:
        if http_client is not None:
            resp = await http_client.get(url, headers=ff._headers, params=params)
        else:
            async with httpx.AsyncClient(timeout=ff.timeout) as client:
                resp = await client.get(url, headers=ff._headers, params=params)
    except httpx.HTTPError as exc:
        raise FireflyUnavailableError(
            f"Cannot reach Firefly III at {ff.base_url}: {exc}"
        ) from exc

    if resp.status_code == 404:
        raise FireflyNotFoundError(f"Firefly III resource not found on {path}")
    if resp.status_code == 422:
        raise FireflyValidationError(f"Firefly III validation failed on {path}", detail=resp.text)
    if resp.status_code >= 400:
        raise FireflyUnavailableError(
            f"Firefly III API error (HTTP {resp.status_code}) on {path}",
            status_code=503,
        )
    if resp.status_code == 204 or not resp.content:
        return {}
    return resp.json()


async def fetch_summary_basic(
    ff: FireflyClient,
    start_date: str,
    end_date: str,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Call GET /api/v1/summary/basic?start=...&end=... and return raw top-level dict."""
    data = await _get_json(
        ff,
        "/api/v1/summary/basic",
        params={"start": start_date, "end": end_date},
        http_client=http_client,
    )
    return data if isinstance(data, dict) else {}


async def fetch_expense_category_insights(
    ff: FireflyClient,
    start_date: str,
    end_date: str,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> list[dict[str, Any]]:
    """Fetch /insight/expense/category + /no-category, negating Firefly negative differences."""
    params = {"start": start_date, "end": end_date}
    cat_raw = await _get_json(
        ff, "/api/v1/insight/expense/category", params=params, http_client=http_client
    )
    try:
        nocat_raw = await _get_json(
            ff, "/api/v1/insight/expense/no-category", params=params, http_client=http_client
        )
    except (FireflyNotFoundError, FireflyUnavailableError):
        nocat_raw = []

    items: list[dict[str, Any]] = []
    for raw_list, fallback_name in ((cat_raw, "其他"), (nocat_raw, "未分類")):
        if not isinstance(raw_list, list):
            continue
        for entry in raw_list:
            if not isinstance(entry, dict):
                continue
            raw_diff = entry.get("difference")
            if raw_diff is None:
                raw_diff = entry.get("difference_float", "0")
            # Firefly /insight/expense/* returns NEGATIVE numbers for expenses (e.g. "-15200.00")
            amt = -_to_decimal(raw_diff)
            if amt <= 0:
                continue
            name = str(entry.get("name") or "").strip() or fallback_name
            curr = str(entry.get("currency_code") or "").strip().upper()
            if not curr:
                continue
            items.append({"category": name, "currency_code": curr, "amount": amt})
    return items


async def fetch_accounts_as_of(
    ff: FireflyClient,
    as_of_date: str | None = None,
    *,
    account_type: str = "asset",
    http_client: httpx.AsyncClient | None = None,
) -> list[dict[str, Any]]:
    """Fetch all paginated Firefly accounts as of YYYY-MM-DD with Decimal balances & include_net_worth."""
    page = 1
    results: list[dict[str, Any]] = []
    while True:
        params: dict[str, Any] = {"type": account_type, "page": page}
        if as_of_date:
            params["date"] = as_of_date
        data = await _get_json(ff, "/api/v1/accounts", params=params, http_client=http_client)
        raw_list = data.get("data", []) if isinstance(data, dict) else []
        if isinstance(raw_list, list):
            for item in raw_list:
                if not isinstance(item, dict):
                    continue
                attrs = item.get("attributes") or {}
                if attrs.get("active", True) is False:
                    continue
                acc_id = str(item.get("id") or "").strip()
                if not acc_id:
                    continue
                in_nw = bool(attrs.get("include_net_worth", False)) if account_type == "asset" else False
                results.append(
                    {
                        "id": acc_id,
                        "name": str(attrs.get("name") or "").strip(),
                        "currency_code": str(attrs.get("currency_code") or "TWD").strip().upper(),
                        "account_type": account_type,
                        "current_balance": _to_decimal(attrs.get("current_balance", "0")),
                        "include_net_worth": in_nw,
                    }
                )
        meta = (data.get("meta") or {}).get("pagination", {}) if isinstance(data, dict) else {}
        total_pages = int(meta.get("total_pages", 1) or 1)
        if page >= total_pages or not raw_list:
            break
        page += 1
    return results
