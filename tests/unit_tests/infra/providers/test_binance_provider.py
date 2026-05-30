"""Unit + integration tests for BinanceDataProvider."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from core.interfaces.financial_data_provider import OHLCVBar
from infra.services.providers.binance_provider import BinanceDataProvider


def test_normalize_symbol_no_change() -> None:
    provider = BinanceDataProvider.__new__(BinanceDataProvider)
    assert provider.normalize_symbol("BTCUSDT") == "BTCUSDT"
    assert provider.normalize_symbol("btcusdt") == "BTCUSDT"


def test_provider_name() -> None:
    provider = BinanceDataProvider.__new__(BinanceDataProvider)
    assert provider.provider_name == "binance"


def test_supports_buy_sell_split() -> None:
    provider = BinanceDataProvider.__new__(BinanceDataProvider)
    assert provider.supports_buy_sell_split is True


def test_to_ohlcv_bar_maps_correctly() -> None:
    provider = BinanceDataProvider.__new__(BinanceDataProvider)
    # Minimal Binance kline list (indices matter)
    raw = [
        1_700_000_000_000,  # [0] open time ms
        "95000.0",          # [1] open
        "96000.0",          # [2] high
        "94000.0",          # [3] low
        "95500.0",          # [4] close
        "100.0",            # [5] base volume
        1_700_003_600_000,  # [6] close time ms
        "9500000.0",        # [7] quote volume
        1500,               # [8] num_trades
        "60.0",             # [9] taker buy base volume
        "5700000.0",        # [10] taker buy quote volume
        "0",                # [11] ignore
    ]
    bar = provider._to_ohlcv_bar(raw)
    assert isinstance(bar, OHLCVBar)
    assert bar.open == pytest.approx(95000.0)
    assert bar.high == pytest.approx(96000.0)
    assert bar.volume == pytest.approx(100.0)
    assert bar.buy_volume == pytest.approx(60.0)
    assert bar.sell_volume == pytest.approx(40.0)
    assert bar.buy_sell_ratio == pytest.approx(0.6)
    assert bar.num_trades == 1500
    assert bar.provider == "binance"


@pytest.mark.asyncio
async def test_get_ohlcv_returns_ohlcvbars():
    """Integration test — requires real Binance API access."""
    provider = BinanceDataProvider()
    end = datetime.utcnow()
    start = end - timedelta(days=3)
    try:
        bars = await provider.get_ohlcv("BTCUSDT", "1h", start, end)
    except Exception:
        pytest.skip("Binance API not reachable in this environment")
    assert isinstance(bars, list)
    assert len(bars) > 0
    assert all(isinstance(b, OHLCVBar) for b in bars)
    assert all(b.provider == "binance" for b in bars)
    assert all(b.buy_volume is not None for b in bars)


@pytest.mark.asyncio
async def test_get_ohlcv_7_days_daily():
    """Integration test — daily bars for 7 days."""
    provider = BinanceDataProvider()
    end = datetime.utcnow()
    start = end - timedelta(days=7)
    try:
        bars = await provider.get_ohlcv("BTCUSDT", "1d", start, end)
    except Exception:
        pytest.skip("Binance API not reachable in this environment")
    assert len(bars) >= 6  # allow for partial current day
