"""Treg price fallbacks (plan 021): parsers on the recorded answers, the chain, the factory - free tier.

Fixtures under ``fixtures/treg/`` are the real Treg answers of the 2026-11-07 probe
(``request`` = what was sent and what came back; ``data`` = the provider's body).
"""
from __future__ import annotations

import json
import logging
import math
from datetime import datetime
from pathlib import Path

import httpx
import pytest

from core.config.settings import settings
from core.exceptions.errors import ExternalAPIError
from core.interfaces.financial_data_provider import OHLCVBar
from infra.services.providers.factory import create_price_provider
from infra.services.providers.fallback_provider import FallbackDataProvider
from infra.services.providers.treg_prices import clean_bars, split_symbol, spot_check_close, to_naive_utc
from infra.services.providers.treg_tiingo_provider import TregTiingoCryptoProvider
from infra.services.providers.treg_twelvedata_provider import TregTwelveDataProvider
from infra.services.providers.yfinance_provider import YFinanceDataProvider
from infra.services.treg_service import TregService

FIXTURES = Path(__file__).parent / "fixtures" / "treg"
START, END = datetime(2026, 11, 1), datetime(2026, 11, 7)


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def service(handler) -> TregService:
    return TregService(api_key="trg_test", transport=httpx.MockTransport(handler))


def answer(name: str, status: int = 200):
    """A transport handler that always returns the fixture's body."""
    body = fixture(name)["data"]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=body, headers={"X-Treg-Cost-Micro": "0"})
    return handler


# --- pure helpers --------------------------------------------------------------


def test_split_symbol_and_provider_symbol_maps():
    assert split_symbol("BTCUSDT") == ("BTC", "USD")
    assert split_symbol("STRKUSDT") == ("STRK", "USD")
    assert split_symbol("PAXGUSD") == ("PAXG", "USD")
    assert TregTiingoCryptoProvider(service(answer("tiingo_btcusd_1day"))).normalize_symbol("STRKUSDT") == "strkusd"
    assert TregTwelveDataProvider(service(answer("twelvedata_btcusd_1day"))).normalize_symbol("STRKUSDT") == "STRK/USD"


def test_to_naive_utc_accepts_every_recorded_shape():
    assert to_naive_utc("2026-11-01T00:00:00+00:00") == datetime(2026, 11, 1)
    assert to_naive_utc("2026-11-06 13:00:00") == datetime(2026, 11, 6, 13)
    assert to_naive_utc("2026-11-06") == datetime(2026, 11, 6)
    assert to_naive_utc("2026-11-06T02:00:00+02:00") == datetime(2026, 11, 6)
    assert to_naive_utc("n/a") is None


def _bar(ts: datetime, close: float = 100.0, provider: str = "x") -> OHLCVBar:
    return OHLCVBar(timestamp=ts, open=close, high=close, low=close, close=close,
                    volume=1.0, quote_volume=close, provider=provider)


def test_clean_bars_sorts_dedupes_windows_and_rejects_bad_closes(caplog):
    bars = [
        _bar(datetime(2026, 11, 3), 3.0), _bar(datetime(2026, 11, 1), 1.0), _bar(datetime(2026, 11, 1), 1.5),
        _bar(datetime(2026, 11, 2), math.nan), _bar(datetime(2026, 11, 4), 0.0), _bar(datetime(2026, 11, 7), 7.0),
        _bar(datetime(2026, 10, 31), 9.0),
    ]
    with caplog.at_level(logging.WARNING):
        kept = clean_bars(bars, START, END)
    assert [(b.timestamp.day, b.close) for b in kept] == [(1, 1.5), (3, 3.0)]
    assert any("price_bars_rejected" in r.getMessage() for r in caplog.records)


# --- Tiingo through Treg -------------------------------------------------------


async def test_tiingo_daily_bars_from_the_recorded_answer():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["headers"] = str(request.url), request.headers
        return answer("tiingo_btcusd_1day")(request)

    bars = await TregTiingoCryptoProvider(service(handler)).get_ohlcv("BTCUSDT", "1d", START, END)
    assert "tiingo.crypto.prices" in seen["url"] and "tickers=btcusd" in seen["url"]
    assert "resampleFreq=1day" in seen["url"] and "startDate=2026-11-01" in seen["url"] and "endDate=2026-11-07" in seen["url"]
    assert seen["headers"]["X-Treg-Token"] == "trg_test" and "X-Treg-Route-Max-Cost" in seen["headers"]
    assert [b.timestamp for b in bars] == [datetime(2026, 11, d) for d in range(1, 7)]
    assert all(b.provider == "treg_tiingo" and b.timestamp.tzinfo is None for b in bars)
    assert bars[-1].close == pytest.approx(75742.61, abs=1.0) and bars[-1].volume > 0 and bars[-1].quote_volume > 0
    assert bars[-1].num_trades and bars[-1].num_trades > 0


async def test_tiingo_hourly_bars_respect_the_exclusive_end():
    provider = TregTiingoCryptoProvider(service(answer("tiingo_btcusd_1hour")))
    # The recorded answer holds 25 bars, 2026-11-05T00 .. 2026-11-06T00 (endDate is inclusive).
    bars = await provider.get_ohlcv("BTCUSDT", "1h", datetime(2026, 11, 5), datetime(2026, 11, 6))
    assert len(bars) == 24 and bars[0].timestamp == datetime(2026, 11, 5) and bars[-1].timestamp == datetime(2026, 11, 5, 23)
    assert [b.timestamp for b in bars] == sorted(b.timestamp for b in bars)


async def test_tiingo_picks_its_own_series_out_of_a_multi_ticker_answer():
    provider = TregTiingoCryptoProvider(service(answer("tiingo_eth_strk_1day")))
    strk = await provider.get_ohlcv("STRKUSDT", "1d", START, END)
    eth = await provider.get_ohlcv("ETHUSDT", "1d", START, END)
    assert len(strk) == 6 and len(eth) == 6
    assert strk[-1].close == pytest.approx(0.0408, abs=0.001) and eth[-1].close == pytest.approx(2235.55, abs=1.0)


async def test_tiingo_refuses_other_intervals_and_bad_answers():
    provider = TregTiingoCryptoProvider(service(answer("tiingo_btcusd_1day")))
    with pytest.raises(ExternalAPIError):
        await provider.get_ohlcv("BTCUSDT", "5m", START, END)
    refused = TregTiingoCryptoProvider(service(answer("coingecko_ohlc_bitcoin_7d", status=404)))
    with pytest.raises(ExternalAPIError, match="http 404"):
        await refused.get_ohlcv("BTCUSDT", "1d", START, END)


async def test_treg_call_is_retried_once_after_a_transport_failure():
    calls = {"n": 0}

    def flaky(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("down")
        return answer("tiingo_btcusd_1day")(request)

    bars = await TregTiingoCryptoProvider(service(flaky)).get_ohlcv("BTCUSDT", "1d", START, END)
    assert calls["n"] == 2 and len(bars) == 6

    def always_down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")
    with pytest.raises(ExternalAPIError):
        await TregTiingoCryptoProvider(service(always_down)).get_ohlcv("BTCUSDT", "1d", START, END)


# --- Twelve Data through Treg --------------------------------------------------


async def test_twelvedata_daily_bars_are_ascending_without_volume():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return answer("twelvedata_strkusd_1day_window")(request)

    bars = await TregTwelveDataProvider(service(handler)).get_ohlcv("STRKUSDT", "1d", START, END)
    assert "twelvedata.time-series" in seen["url"] and "symbol=STRK%2FUSD" in seen["url"]
    assert "interval=1day" in seen["url"] and "timezone=UTC" in seen["url"] and "start_date=2026-11-01" in seen["url"]
    assert [b.timestamp for b in bars] == [datetime(2026, 11, d) for d in range(1, 7)]
    assert all(b.provider == "treg_twelvedata" and b.volume == 0.0 for b in bars)
    assert bars[-1].close == pytest.approx(0.04083, abs=1e-5)


async def test_twelvedata_hourly_window_and_error_body():
    provider = TregTwelveDataProvider(service(answer("twelvedata_btcusd_1h_window")))
    bars = await provider.get_ohlcv("BTCUSDT", "1h", datetime(2026, 11, 5), datetime(2026, 11, 6))
    assert len(bars) == 24 and bars[0].timestamp == datetime(2026, 11, 5) and bars[-1].timestamp == datetime(2026, 11, 5, 23)

    def bad_symbol(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": 400, "message": "symbol not found", "status": "error"})
    with pytest.raises(ExternalAPIError, match="symbol not found"):
        await TregTwelveDataProvider(service(bad_symbol)).get_ohlcv("NOPEUSDT", "1h", START, END)


# --- the chain -----------------------------------------------------------------


class _YahooDown(YFinanceDataProvider):
    async def get_ohlcv(self, symbol, interval, start, end=None):
        raise RuntimeError("yahoo down")


async def test_yahoo_failure_is_served_by_treg_tiingo():
    chain = FallbackDataProvider([
        _YahooDown(),
        TregTiingoCryptoProvider(service(answer("tiingo_btcusd_1day"))),
        TregTwelveDataProvider(service(answer("twelvedata_btcusd_1day"))),
    ])
    bars = await chain.get_ohlcv("BTCUSDT", "1d", START, END)
    assert bars and all(b.provider == "treg_tiingo" for b in bars)


async def test_yahoo_and_tiingo_failures_are_served_by_treg_twelvedata():
    def tiingo_out(request: httpx.Request) -> httpx.Response:
        return httpx.Response(402, json={"detail": {"error": "trial pool exhausted"}})

    chain = FallbackDataProvider([
        _YahooDown(),
        TregTiingoCryptoProvider(service(tiingo_out)),
        TregTwelveDataProvider(service(answer("twelvedata_strkusd_1day_window"))),
    ])
    bars = await chain.get_ohlcv("STRKUSDT", "1d", START, END)
    assert bars and all(b.provider == "treg_twelvedata" for b in bars)


def test_factory_builds_the_default_chain_with_a_treg_key(monkeypatch):
    monkeypatch.setattr(settings, "treg_api_key", "trg_test")
    chain = create_price_provider(["yfinance", "treg_tiingo", "treg_twelvedata"])
    assert isinstance(chain, FallbackDataProvider)
    assert chain.provider_name == "fallback[yfinance,treg_tiingo,treg_twelvedata]"


def test_factory_runs_yahoo_alone_without_a_treg_key(monkeypatch, caplog):
    monkeypatch.setattr(settings, "treg_api_key", "")
    with caplog.at_level(logging.WARNING):
        provider = create_price_provider(["yfinance", "treg_tiingo", "treg_twelvedata"])
    assert isinstance(provider, YFinanceDataProvider)
    warnings = [r for r in caplog.records if "TREG_API_KEY is empty" in r.getMessage()]
    assert len(warnings) == 1
    with pytest.raises(ValueError):
        create_price_provider(["treg_tiingo"])


# --- the live spot check -------------------------------------------------------


async def test_spot_check_warns_only_beyond_one_percent(caplog):
    treg = service(answer("crawl4ai_rankings"))         # BTC live price 75898
    with caplog.at_level(logging.INFO):
        close_diff = await spot_check_close(treg, "BTCUSDT", 75898 * 1.004)
    assert close_diff == pytest.approx(0.4, abs=0.01)
    assert not any("price_spot_check_mismatch" in r.getMessage() for r in caplog.records)

    caplog.clear()
    with caplog.at_level(logging.WARNING):
        far_diff = await spot_check_close(treg, "BTCUSDT", 75898 * 1.05)
    assert far_diff == pytest.approx(5.0, abs=0.01)
    assert any("price_spot_check_mismatch" in r.getMessage() for r in caplog.records)

    assert await spot_check_close(treg, "NOPEUSDT", 1.0) is None
    assert await spot_check_close(TregService(api_key=""), "BTCUSDT", 1.0) is None
