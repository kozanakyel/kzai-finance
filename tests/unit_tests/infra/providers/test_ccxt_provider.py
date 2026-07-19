"""Unit + integration tests for CCXTDataProvider."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from core.interfaces.financial_data_provider import OHLCVBar
from infra.services.providers.ccxt_provider import CCXTDataProvider


def test_normalize_symbol_btcusdt() -> None:
    provider = CCXTDataProvider()
    assert provider.normalize_symbol("BTCUSDT") == "BTC/USDT"


def test_provider_name_default() -> None:
    provider = CCXTDataProvider()
    assert provider.provider_name == "ccxt_binance"


def test_provider_name_custom_exchange() -> None:
    provider = CCXTDataProvider(exchange_id="kraken")
    assert provider.provider_name == "ccxt_kraken"


def test_supports_buy_sell_split_is_false() -> None:
    provider = CCXTDataProvider()
    assert provider.supports_buy_sell_split is False


def test_to_ohlcv_bar_maps_correctly() -> None:
    # __new__ would skip __init__ and leave _exchange_id unset; the constructor
    # is already lazy (no exchange client is created until _get_exchange()).
    provider = CCXTDataProvider()
    raw = [1_700_000_000_000, 95000.0, 96000.0, 94000.0, 95500.0, 100.0]
    bar = provider._to_ohlcv_bar(raw)
    assert isinstance(bar, OHLCVBar)
    assert bar.open == pytest.approx(95000.0)
    assert bar.volume == pytest.approx(100.0)
    assert bar.buy_volume is None
    assert bar.buy_sell_ratio is None


@pytest.mark.asyncio
async def test_get_ohlcv_returns_ohlcvbars():
    """Integration test — uses ccxt's public Binance endpoint (no auth needed)."""
    provider = CCXTDataProvider()
    end = datetime.utcnow()
    start = end - timedelta(days=3)
    try:
        bars = await provider.get_ohlcv("BTCUSDT", "1h", start, end)
    except ImportError:
        pytest.skip("ccxt not installed")
    except Exception as exc:
        pytest.skip(f"ccxt unavailable: {exc}")
    assert isinstance(bars, list)
    assert len(bars) > 0
    assert all(isinstance(b, OHLCVBar) for b in bars)
    assert all("ccxt" in b.provider for b in bars)
