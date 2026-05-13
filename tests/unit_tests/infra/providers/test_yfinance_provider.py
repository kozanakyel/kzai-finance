"""Unit + integration tests for YFinanceDataProvider."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from core.interfaces.financial_data_provider import OHLCVBar
from infra.services.providers.yfinance_provider import YFinanceDataProvider


def test_normalize_symbol_btcusdt() -> None:
    provider = YFinanceDataProvider()
    assert provider.normalize_symbol("BTCUSDT") == "BTC-USD"


def test_normalize_symbol_ethusdt() -> None:
    provider = YFinanceDataProvider()
    assert provider.normalize_symbol("ETHUSDT") == "ETH-USD"


def test_normalize_symbol_unknown_pair() -> None:
    provider = YFinanceDataProvider()
    assert provider.normalize_symbol("ARBUSDT") == "ARB-USD"


def test_provider_name() -> None:
    provider = YFinanceDataProvider()
    assert provider.provider_name == "yfinance"


def test_supports_buy_sell_split_is_false() -> None:
    provider = YFinanceDataProvider()
    assert provider.supports_buy_sell_split is False


@pytest.mark.asyncio
async def test_get_ohlcv_returns_ohlcvbars():
    """Integration test — yfinance works without API keys."""
    provider = YFinanceDataProvider()
    end = datetime.utcnow()
    start = end - timedelta(days=5)
    try:
        bars = await provider.get_ohlcv("BTCUSDT", "1h", start, end)
    except ImportError:
        pytest.skip("yfinance not installed")
    except Exception as exc:
        pytest.skip(f"yfinance unavailable: {exc}")
    assert isinstance(bars, list)
    assert len(bars) > 0
    assert all(isinstance(b, OHLCVBar) for b in bars)
    assert all(b.provider == "yfinance" for b in bars)


@pytest.mark.asyncio
async def test_buy_sell_fields_are_none():
    """yfinance does not provide taker volume — fields must be None."""
    provider = YFinanceDataProvider()
    end = datetime.utcnow()
    start = end - timedelta(days=3)
    try:
        bars = await provider.get_ohlcv("BTCUSDT", "1h", start, end)
    except (ImportError, Exception):
        pytest.skip("yfinance not available")
    if not bars:
        pytest.skip("No bars returned")
    assert all(b.buy_volume is None for b in bars)
    assert all(b.sell_volume is None for b in bars)
    assert all(b.buy_sell_ratio is None for b in bars)
