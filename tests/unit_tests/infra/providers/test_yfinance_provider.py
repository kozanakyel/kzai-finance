"""Unit + integration tests for YFinanceDataProvider."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from core.interfaces.financial_data_provider import OHLCVBar
from infra.services.providers.yfinance_provider import YFinanceDataProvider

# Errors that mean "our code is wrong", not "the network is down". A bare
# `except Exception: pytest.skip(...)` once hid a TypeError here for months and
# kept a completely broken provider green — these must always re-raise.
_BUG_ERRORS = (TypeError, AttributeError, NameError, KeyError, IndexError)


async def _fetch_or_skip(provider, interval, start, end):
    """Fetch bars; skip only on genuine unavailability, never on a code bug."""
    try:
        return await provider.get_ohlcv("BTCUSDT", interval, start, end)
    except ImportError:
        pytest.skip("yfinance not installed")
    except _BUG_ERRORS:
        raise
    except Exception as exc:
        pytest.skip(f"yfinance unavailable (network/upstream): {exc}")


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
    bars = await _fetch_or_skip(provider, "1h", start, end)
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
    bars = await _fetch_or_skip(provider, "1h", start, end)
    if not bars:
        pytest.skip("No bars returned")
    assert all(b.buy_volume is None for b in bars)
    assert all(b.sell_volume is None for b in bars)
    assert all(b.buy_sell_ratio is None for b in bars)
