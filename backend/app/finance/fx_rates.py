"""Zero-key FX rate fetcher with 12h SQLite cache, manual overrides, and Decimal conversion."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import aiosqlite
import httpx

from app.finance.report_schemas import FxRatesResponse

logger = logging.getLogger("finance.fx_rates")

FX_API_URL_TEMPLATE = "https://open.er-api.com/v6/latest/{base}"
FX_CACHE_TTL_HOURS = 12
FX_TIMEOUT_SEC = 3.0
FX_CACHE_KEY = "fx_rates_cache_json"
FX_MANUAL_KEY = "fx_rates_manual_json"
COMMON_DISPLAY_CURRENCIES = ("USD", "EUR", "JPY", "GBP", "CNY", "HKD", "AUD", "CAD", "SGD", "TWD")


@dataclass(slots=True)
class FxSnapshot:
    """In-memory normalized FX rate state for deterministic Decimal math."""

    base_currency: str
    cached_base: str
    cached_rates: dict[str, Decimal] = field(default_factory=dict)
    manual_overrides: dict[str, Decimal] = field(default_factory=dict)
    fetched_at: str | None = None
    source: str = "none"
    is_stale: bool = False


def _to_pos_decimal(raw: object) -> Decimal | None:
    try:
        val = Decimal(str(raw).strip())
        return val if val > 0 else None
    except (InvalidOperation, ValueError, TypeError, AttributeError):
        return None


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw)
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except ValueError:
        return None


async def get_base_currency(db: aiosqlite.Connection) -> str:
    """Read the project's canonical base currency from app_settings['currency']."""
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = 'currency'")).fetchone()
    return (str(row["value"]).strip().upper() if row and row["value"] else "TWD") or "TWD"


async def _load_json_setting(db: aiosqlite.Connection, key: str) -> dict[str, object]:
    row = await (await db.execute("SELECT value FROM app_settings WHERE key = ?", (key,))).fetchone()
    if not row or not row["value"]:
        return {}
    try:
        parsed = json.loads(str(row["value"]))
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


async def _save_json_setting(db: aiosqlite.Connection, key: str, payload: dict[str, object]) -> None:
    await db.execute(
        """
        INSERT INTO app_settings (key, value, is_secret, updated_at)
        VALUES (?, ?, 0, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
        """,
        (key, json.dumps(payload, ensure_ascii=False)),
    )
    await db.commit()


def _load_manual_overrides(raw_map: dict[str, object]) -> dict[str, Decimal]:
    result: dict[str, Decimal] = {}
    for code, val in raw_map.items():
        clean_code = str(code or "").strip().upper()
        dec = _to_pos_decimal(val)
        if clean_code and dec is not None:
            result[clean_code] = dec
    return result


def _load_cached_rates(raw_cache: dict[str, object]) -> tuple[str, dict[str, Decimal], str | None, str]:
    cached_base = str(raw_cache.get("base") or "").strip().upper()
    fetched_at = str(raw_cache.get("fetched_at") or "").strip() or None
    source = str(raw_cache.get("source") or "cache").strip() or "cache"
    raw_rates = raw_cache.get("rates")
    parsed_rates: dict[str, Decimal] = {}
    if isinstance(raw_rates, dict):
        for code, val in raw_rates.items():
            dec = _to_pos_decimal(val)
            if dec is not None:
                parsed_rates[str(code).strip().upper()] = dec
    return cached_base, parsed_rates, fetched_at, source


async def get_fx_rates(
    db: aiosqlite.Connection,
    base_currency: str | None = None,
    *,
    force_refresh: bool = False,
    now_utc: datetime | None = None,
) -> FxSnapshot:
    """Resolve FX rates via manual overrides + 12h SQLite cache + open.er-api.com fallback."""
    base = (base_currency or await get_base_currency(db)).strip().upper() or "TWD"
    ref_now = now_utc or datetime.now(UTC)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=UTC)

    manual_overrides = _load_manual_overrides(await _load_json_setting(db, FX_MANUAL_KEY))
    raw_cache = await _load_json_setting(db, FX_CACHE_KEY)
    cached_base, cached_rates, fetched_at, source = _load_cached_rates(raw_cache)

    fetched_dt = _parse_iso(fetched_at)
    cache_fresh = (
        not force_refresh
        and cached_base == base
        and bool(cached_rates)
        and fetched_dt is not None
        and (ref_now - fetched_dt) < timedelta(hours=FX_CACHE_TTL_HOURS)
    )
    if cache_fresh:
        return FxSnapshot(
            base_currency=base,
            cached_base=cached_base,
            cached_rates=cached_rates,
            manual_overrides=manual_overrides,
            fetched_at=fetched_at,
            source=source,
            is_stale=False,
        )

    url = FX_API_URL_TEMPLATE.format(base=base)
    try:
        async with httpx.AsyncClient(timeout=FX_TIMEOUT_SEC) as client:
            resp = await client.get(url)
        if resp.status_code == 200:
            body = resp.json()
            raw_rates_obj = body.get("rates") if isinstance(body, dict) else None
            if isinstance(raw_rates_obj, dict) and raw_rates_obj:
                new_rates: dict[str, Decimal] = {}
                serialized_rates: dict[str, str] = {}
                for k, v in raw_rates_obj.items():
                    dec = _to_pos_decimal(v)
                    if dec is not None:
                        code = str(k).strip().upper()
                        new_rates[code] = dec
                        serialized_rates[code] = str(dec)
                if new_rates:
                    now_iso = ref_now.strftime("%Y-%m-%dT%H:%M:%SZ")
                    await _save_json_setting(
                        db,
                        FX_CACHE_KEY,
                        {
                            "base": base,
                            "rates": serialized_rates,
                            "fetched_at": now_iso,
                            "source": "open.er-api.com",
                        },
                    )
                    return FxSnapshot(
                        base_currency=base,
                        cached_base=base,
                        cached_rates=new_rates,
                        manual_overrides=manual_overrides,
                        fetched_at=now_iso,
                        source="open.er-api.com",
                        is_stale=False,
                    )
    except (httpx.HTTPError, ValueError, TypeError, OSError) as exc:
        logger.warning("FX rate fetch failed (%s), degrading gracefully to cache/manual.", exc)

    has_fallback = bool(cached_rates)
    return FxSnapshot(
        base_currency=base,
        cached_base=cached_base or base,
        cached_rates=cached_rates,
        manual_overrides=manual_overrides,
        fetched_at=fetched_at,
        source=source if has_fallback else ("manual" if manual_overrides else "unavailable"),
        is_stale=True if has_fallback else bool(not manual_overrides),
    )


def convert_to_base_decimal(
    amount: Decimal,
    currency: str,
    snapshot: FxSnapshot,
) -> Decimal | None:
    """Convert native-currency Decimal amount to base currency (never divides/multiplies backwards)."""
    cur = currency.strip().upper()
    base = snapshot.base_currency.strip().upper()
    if cur == base:
        return amount
    if cur in snapshot.manual_overrides:
        return amount * snapshot.manual_overrides[cur]
    if not snapshot.cached_rates:
        return None
    if snapshot.cached_base == base:
        rate = snapshot.cached_rates.get(cur)
        return (amount / rate) if (rate is not None and rate > 0) else None
    # Offline triangulation when user switched base currency after caching another base
    rate_cur = Decimal(1) if cur == snapshot.cached_base else snapshot.cached_rates.get(cur)
    rate_base = snapshot.cached_rates.get(base)
    if rate_cur is not None and rate_cur > 0 and rate_base is not None and rate_base > 0:
        return (amount * rate_base) / rate_cur
    return None


def get_display_rate_to_base(currency: str, snapshot: FxSnapshot) -> Decimal | None:
    """Return 1 <currency> = X <base_currency> as a Decimal (or None if unavailable)."""
    return convert_to_base_decimal(Decimal(1), currency, snapshot)


def build_fx_rates_response(snapshot: FxSnapshot, currencies: list[str] | None = None) -> FxRatesResponse:
    """Serialize FxSnapshot into API response with display rates 1 CUR = X BASE."""
    target_codes = set(currencies or COMMON_DISPLAY_CURRENCIES) | set(snapshot.manual_overrides.keys())
    target_codes.discard(snapshot.base_currency)
    rates_to_base: dict[str, str] = {}
    for code in sorted(target_codes):
        rate = get_display_rate_to_base(code, snapshot)
        if rate is not None:
            rates_to_base[code] = str(rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
    return FxRatesResponse(
        base_currency=snapshot.base_currency,
        rates_to_base=rates_to_base,
        manual_overrides={k: str(v) for k, v in sorted(snapshot.manual_overrides.items())},
        fetched_at=snapshot.fetched_at,
        source=snapshot.source,
        is_stale=snapshot.is_stale,
    )


async def update_manual_fx_rates(
    db: aiosqlite.Connection,
    overrides: dict[str, str | float | None],
) -> FxRatesResponse:
    """Persist manual fixed FX rate overrides (1 FOREIGN = X BASE) into app_settings."""
    clean: dict[str, str] = {}
    for code, raw_val in overrides.items():
        clean_code = str(code or "").strip().upper()
        if not clean_code or raw_val is None or str(raw_val).strip() == "":
            continue
        dec = _to_pos_decimal(raw_val)
        if dec is None:
            raise ValueError(f"Invalid positive FX rate for {clean_code}: {raw_val}")
        clean[clean_code] = str(dec)
    await _save_json_setting(db, FX_MANUAL_KEY, clean)
    snap = await get_fx_rates(db)
    return build_fx_rates_response(snap)
