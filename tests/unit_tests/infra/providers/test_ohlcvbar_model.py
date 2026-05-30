"""Unit tests for the OHLCVBar Pydantic model."""
from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from core.interfaces.financial_data_provider import OHLCVBar


def _bar(**overrides) -> OHLCVBar:
    defaults = dict(
        timestamp=datetime(2026, 1, 1, 12, 0, 0),
        open=95000.0,
        high=96000.0,
        low=94000.0,
        close=95500.0,
        volume=100.0,
        quote_volume=9_500_000.0,
        provider="binance",
    )
    defaults.update(overrides)
    return OHLCVBar(**defaults)


def test_full_bar_with_buy_sell() -> None:
    bar = _bar(buy_volume=60.0, sell_volume=40.0, buy_sell_ratio=0.6, num_trades=1500)
    assert bar.buy_volume == 60.0
    assert bar.sell_volume == 40.0
    assert bar.buy_sell_ratio == pytest.approx(0.6)
    assert bar.num_trades == 1500


def test_bar_without_buy_sell_defaults_to_none() -> None:
    bar = _bar()
    assert bar.buy_volume is None
    assert bar.sell_volume is None
    assert bar.buy_sell_ratio is None
    assert bar.num_trades is None


def test_provider_field_is_propagated() -> None:
    bar = _bar(provider="yfinance")
    assert bar.provider == "yfinance"


def test_ccxt_provider_name() -> None:
    bar = _bar(provider="ccxt_binance")
    assert bar.provider == "ccxt_binance"


def test_invalid_missing_required_field() -> None:
    with pytest.raises(ValidationError):
        OHLCVBar(
            timestamp=datetime(2026, 1, 1),
            open=100.0,
            # missing high, low, close, volume, quote_volume, provider
        )


def test_timestamp_is_datetime() -> None:
    bar = _bar()
    assert isinstance(bar.timestamp, datetime)
