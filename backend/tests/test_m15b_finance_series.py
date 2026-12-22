"""Tests for M15B-1 monthly daily_series aggregation on GET /api/v1/finance/summary."""

import calendar
from datetime import date

import httpx
import respx
from app.finance.series import build_daily_series
from app.main import app
from fastapi.testclient import TestClient

MOCK_FIREFLY_URL = "http://mock-firefly.local:18080"


def test_build_daily_series_aggregates_and_masks_future_days() -> None:
    """Verify daily totals, monotonic cumulative_spent, tx_count, and None on future days."""
    ref_today = date(2026, 2, 10)
    splits = [
        {"amount": "120.50", "date": "2026-02-01T12:00:00+08:00"},
        {"amount": "79.50", "date": "2026-02-01T19:30:00+08:00"},
        {"amount": "350.00", "date": "2026-02-05T08:15:00+08:00"},
        {"amount": "45.25", "date": "2026-02-10T21:00:00+08:00"},
        # Future-dated transaction should not pollute future buckets
        {"amount": "999.00", "date": "2026-02-20T09:00:00+08:00"},
    ]

    series = build_daily_series(splits, today_local=ref_today, tz_name="Asia/Taipei")
    assert len(series) == 28  # Feb 2026

    day1 = series[0]
    assert day1.day == 1
    assert day1.date == "2026-02-01"
    assert day1.daily_spent == 200.0
    assert day1.cumulative_spent == 200.0
    assert day1.tx_count == 2
    assert day1.is_future is False

    day4 = series[3]
    assert day4.daily_spent == 0.0
    assert day4.cumulative_spent == 200.0
    assert day4.tx_count == 0
    assert day4.is_future is False

    day5 = series[4]
    assert day5.daily_spent == 350.0
    assert day5.cumulative_spent == 550.0
    assert day5.tx_count == 1

    day10 = series[9]
    assert day10.daily_spent == 45.25
    assert day10.cumulative_spent == 595.25
    assert day10.tx_count == 1
    assert day10.is_future is False

    # Days 11..28 must be marked future with None cumulative_spent
    for pt in series[10:]:
        assert pt.is_future is True
        assert pt.daily_spent == 0.0
        assert pt.cumulative_spent is None
        assert pt.tx_count == 0

    # Monotonic non-decreasing cumulative_spent up to today
    past_cum = [pt.cumulative_spent for pt in series[:10]]
    assert all(val is not None for val in past_cum)
    assert past_cum == sorted(past_cum)  # type: ignore[type-var]


@respx.mock
def test_finance_summary_endpoint_returns_daily_series_without_extra_firefly_calls() -> None:
    """GET /api/v1/finance/summary returns daily_series using the exact existing 2 Firefly requests."""
    today = date.today()
    first_day = today.replace(day=1).isoformat()
    today_iso = today.isoformat()
    days_in_month = calendar.monthrange(today.year, today.month)[1]

    tx_route = respx.get(f"{MOCK_FIREFLY_URL}/api/v1/transactions").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "1",
                        "attributes": {
                            "transactions": [
                                {
                                    "description": "Breakfast",
                                    "amount": "85.00",
                                    "category_name": "餐飲",
                                    "currency_code": "TWD",
                                    "date": f"{first_day}T08:30:00+08:00",
                                },
                                {
                                    "description": "Dinner",
                                    "amount": "215.00",
                                    "category_name": "餐飲",
                                    "currency_code": "TWD",
                                    "date": f"{today_iso}T19:00:00+08:00",
                                },
                                {
                                    "description": "EUR Coffee",
                                    "amount": "5.00",
                                    "category_name": "餐飲",
                                    "currency_code": "EUR",
                                    "date": f"{today_iso}T10:00:00+08:00",
                                },
                            ]
                        },
                    }
                ]
            },
        )
    )
    budget_route = respx.get(f"{MOCK_FIREFLY_URL}/api/v1/available-budgets").mock(
        return_value=httpx.Response(
            200,
            json={"data": [{"id": "1", "attributes": {"amount": "10000.00", "currency_code": "TWD"}}]},
        )
    )

    with TestClient(app) as client:
        client.put(
            "/api/v1/settings",
            json={
                "firefly_base_url": MOCK_FIREFLY_URL,
                "firefly_api_token": "mock-pat-token-12345678",
                "currency": "TWD",
                "timezone": "Asia/Taipei",
            },
        )
        resp = client.get("/api/v1/finance/summary?range=month&currency=TWD")
        assert resp.status_code == 200
        data = resp.json()

        # Exactly 1 transactions call + 1 available-budgets call (zero extra HTTP calls)
        assert tx_route.call_count == 1
        assert budget_route.call_count == 1

        series = data["daily_series"]
        assert len(series) == days_in_month
        assert data["month_spent"] == 300.0

        today_pt = next(pt for pt in series if pt["date"] == today_iso)
        assert today_pt["is_future"] is False
        assert today_pt["cumulative_spent"] == 300.0
        if today.day == 1:
            assert today_pt["daily_spent"] == 300.0
            assert today_pt["tx_count"] == 2
        else:
            assert today_pt["daily_spent"] == 215.0
            assert today_pt["tx_count"] == 1
            assert series[0]["daily_spent"] == 85.0
            assert series[0]["cumulative_spent"] == 85.0

        for pt in series[today.day :]:
            assert pt["is_future"] is True
            assert pt["cumulative_spent"] is None
