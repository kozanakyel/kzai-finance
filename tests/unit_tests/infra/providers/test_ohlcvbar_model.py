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
