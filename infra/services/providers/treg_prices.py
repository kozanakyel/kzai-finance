"""Shared pieces for the Treg-served price providers (plan 021, Phase 1).

Price chain: Yahoo Finance first (no key), then the Treg catalog providers on the one
Treg token: ``treg_tiingo`` (Tiingo crypto OHLCV, 1-hour and daily, with volume) and
``treg_twelvedata`` (Twelve Data time series, 1h and daily, no volume). Both run on
Treg's own key from a free trial pool of 20 calls per team per day (catalog, 2026-11-07).
CoinGecko was dropped: its Treg endpoints need our own paid CoinGecko key.

Integrity rules live here so every Treg provider applies the same ones: naive UTC
timestamps, the caller's ``[start, end)`` window, NaN or non-positive closes rejected,
duplicates collapsed, bars sorted ascending.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Optional

from core.exceptions.errors import ExternalAPIError
from core.interfaces.financial_data_provider import IFinancialDataProvider, OHLCVBar
from infra.services.treg_service import TregCall, TregService
from utils.logger import get_logger

logger = get_logger(__name__)

TREG_PRICE_TIMEOUT_S = 20.0        # per call; one retry on a transport failure or a 5xx
TREG_PRICE_MAX_COST_USD = 0.001    # X-Treg-Route-Max-Cost: both rungs are $0 on the trial pool
RANKINGS_ENDPOINT = "crawl4ai.crypto.market.rankings"
RANKINGS_MAX_COST_USD = 0.001      # $0.00025 a call (catalog, verified 2026-10-31)
SPOT_CHECK_WARN_PCT = 1.0

# CoinGecko ids for the live spot check; Phase 2 moves these into the asset registry.
COINGECKO_IDS: dict[str, str] = {
    "BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "PAXG": "pax-gold", "STRK": "starknet",
    "BNB": "binancecoin", "XRP": "ripple", "ADA": "cardano", "DOGE": "dogecoin", "AVAX": "avalanche-2",
    "DOT": "polkadot", "LINK": "chainlink", "LTC": "litecoin", "UNI": "uniswap", "ATOM": "cosmos", "NEAR": "near",
}
_QUOTES = ("USDT", "USDC", "USD")


def split_symbol(symbol: str) -> tuple[str, str]:
    """``BTCUSDT`` -> ``("BTC", "USD")``. Stablecoin quotes map to USD (the Treg providers quote in USD)."""
    cleaned = symbol.strip().upper()
    for quote in _QUOTES:
        if cleaned.endswith(quote) and len(cleaned) > len(quote):
            return cleaned[: -len(quote)], "USD"
    if cleaned.endswith("BTC") and len(cleaned) > 3:
        return cleaned[:-3], "BTC"
    return cleaned, "USD"


def to_naive_utc(value: Any) -> Optional[datetime]:
    """ISO 8601 (with or without offset), ``YYYY-MM-DD`` or ``YYYY-MM-DD HH:MM:SS`` -> naive UTC."""
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _bad(x: Optional[float]) -> bool:
    return x is None or math.isnan(x) or math.isinf(x)


def clean_bars(bars: list[OHLCVBar], start: datetime, end: Optional[datetime]) -> list[OHLCVBar]:
    """Keep ``start <= ts < end``, drop NaN/inf prices and non-positive closes, dedupe, sort."""
    kept: dict[datetime, OHLCVBar] = {}
    dropped = 0
    for bar in bars:
        ts = bar.timestamp
        if ts < start or (end is not None and ts >= end):
            continue
        if any(_bad(v) for v in (bar.open, bar.high, bar.low, bar.close)) or bar.close <= 0:
            dropped += 1
            continue
        kept[ts] = bar     # the last one wins when a provider repeats a timestamp
    if dropped:
        logger.warning({"message": "price_bars_rejected", "provider": bars[0].provider, "n": dropped})
    return [kept[ts] for ts in sorted(kept)]


async def call_with_retry(treg: TregService, endpoint: str, *, method: str = "GET",
                          params: Optional[dict] = None, body: Optional[dict] = None,
                          max_cost_usd: float = TREG_PRICE_MAX_COST_USD) -> TregCall:
    """One Treg call, retried once when it never got an answer (status 0) or the gateway answered 5xx."""
    result = await treg.call(endpoint, method=method, params=params, body=body, max_cost_usd=max_cost_usd, live=False)
    if result.status_code == 0 or result.status_code >= 500:
        logger.warning({"message": "treg_price_retry", "endpoint": endpoint, "status": result.status_code})
        result = await treg.call(endpoint, method=method, params=params, body=body, max_cost_usd=max_cost_usd, live=False)
    return result


class TregPriceProvider(IFinancialDataProvider):
    """Base for providers served through Treg: holds the client and the failure contract."""

    def __init__(self, treg: Optional[TregService] = None) -> None:
        self._treg = treg or TregService(timeout_s=TREG_PRICE_TIMEOUT_S)

    @property
    def configured(self) -> bool:
        return self._treg.configured

    async def _fetch(self, endpoint: str, params: dict) -> Any:
        if not self.configured:
            raise ExternalAPIError(f"{self.provider_name}: TREG_API_KEY is not set")
        result = await call_with_retry(self._treg, endpoint, params=params)
        if not result.ok:
            raise ExternalAPIError(
                f"{self.provider_name}: {endpoint} http {result.status_code}: {(result.error or '')[:200]}"
            )
        logger.info({"message": "treg_price_call", "provider": self.provider_name, "endpoint": endpoint,
                     "cost_usd": result.cost_usd, "latency_s": round(result.latency_s, 2)})
        return result.data


async def spot_check_close(treg: TregService, symbol: str, close: float) -> Optional[float]:
    """Compare ``close`` with the live CoinGecko price (via crawl4ai rankings, ~$0.00025).

    Returns the signed difference in percent, or ``None`` when the check could not run.
    Warns when the gap is wider than ``SPOT_CHECK_WARN_PCT``. Never raises.
    """
    base, _ = split_symbol(symbol)
    coin = COINGECKO_IDS.get(base)
    if coin is None or not treg.configured or not close:
        return None
    try:
        result = await call_with_retry(treg, RANKINGS_ENDPOINT, method="POST",
                                       body={"coins": coin, "currency": "usd"}, max_cost_usd=RANKINGS_MAX_COST_USD)
        rows = result.data.get("rows") if result.ok and isinstance(result.data, dict) else None
        live = next((float(r["price"]) for r in rows or [] if str(r.get("symbol", "")).upper() == base), None)
    except Exception as exc:  # noqa: BLE001 - a failed check is a missing check, never a failed run
        logger.warning({"message": "price_spot_check_failed", "symbol": symbol, "error": str(exc)[:200]})
        return None
    if not live:
        return None
    diff_pct = (close - live) / live * 100.0
    payload = {"message": "price_spot_check", "symbol": symbol, "close": close, "live": live,
               "diff_pct": round(diff_pct, 3)}
    if abs(diff_pct) > SPOT_CHECK_WARN_PCT:
        logger.warning({**payload, "message": "price_spot_check_mismatch"})
    else:
        logger.info(payload)
    return diff_pct


__all__ = ["COINGECKO_IDS", "TregPriceProvider", "call_with_retry", "clean_bars", "split_symbol",
           "spot_check_close", "to_naive_utc"]
