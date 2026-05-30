"""Unit tests for FallbackDataProvider."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.exceptions.errors import ExternalAPIError
from core.interfaces.financial_data_provider import IFinancialDataProvider, OHLCVBar
from infra.services.providers.fallback_provider import FallbackDataProvider


def _make_provider(name: str, bars: list[OHLCVBar] | None = None, raises: Exception | None = None):
    """Helper to create a mock provider."""
    p = MagicMock(spec=IFinancialDataProvider)
    p.provider_name = name
    p.supports_buy_sell_split = False

    async def _get_ohlcv(*args, **kwargs):
        if raises:
            raise raises
        return bars or []

    p.get_ohlcv = _get_ohlcv
    return p


def _sample_bars(n: int = 3) -> list[OHLCVBar]:
    return [
        OHLCVBar(
            timestamp=datetime(2026, 1, i + 1),
            open=95000.0, high=96000.0, low=94000.0, close=95500.0,
            volume=100.0, quote_volume=9_500_000.0, provider="mock",
        )
        for i in range(n)
    ]


@pytest.mark.asyncio
async def test_uses_primary_when_available() -> None:
    bars = _sample_bars()
    primary = _make_provider("primary", bars=bars)
    secondary = _make_provider("secondary", bars=_sample_bars(2))

    fp = FallbackDataProvider([primary, secondary])
    result = await fp.get_ohlcv("BTCUSDT", "1h", datetime(2026, 1, 1), datetime(2026, 1, 4))

    assert result == bars
    # secondary should NOT have been called
    assert not hasattr(secondary.get_ohlcv, "called") or secondary.get_ohlcv.call_count == 0


@pytest.mark.asyncio
async def test_falls_back_on_primary_failure() -> None:
    bars = _sample_bars()
    primary = _make_provider("primary", raises=RuntimeError("API down"))
    secondary = _make_provider("secondary", bars=bars)

    fp = FallbackDataProvider([primary, secondary])
    result = await fp.get_ohlcv("BTCUSDT", "1h", datetime(2026, 1, 1), datetime(2026, 1, 4))
    assert result == bars


@pytest.mark.asyncio
async def test_falls_back_when_primary_returns_empty() -> None:
    bars = _sample_bars()
    primary = _make_provider("primary", bars=[])   # empty result
    secondary = _make_provider("secondary", bars=bars)

    fp = FallbackDataProvider([primary, secondary])
    result = await fp.get_ohlcv("BTCUSDT", "1h", datetime(2026, 1, 1), datetime(2026, 1, 4))
    assert result == bars


@pytest.mark.asyncio
async def test_raises_when_all_fail() -> None:
    p1 = _make_provider("p1", raises=RuntimeError("fail 1"))
    p2 = _make_provider("p2", raises=RuntimeError("fail 2"))

    fp = FallbackDataProvider([p1, p2])
    with pytest.raises(ExternalAPIError):
        await fp.get_ohlcv("BTCUSDT", "1h", datetime(2026, 1, 1), datetime(2026, 1, 4))


def test_requires_at_least_one_provider() -> None:
    with pytest.raises(ValueError):
        FallbackDataProvider([])


def test_provider_name_includes_all_children() -> None:
    p1 = _make_provider("binance")
    p2 = _make_provider("yfinance")
    fp = FallbackDataProvider([p1, p2])
    assert "binance" in fp.provider_name
    assert "yfinance" in fp.provider_name


def test_supports_buy_sell_split_true_if_any() -> None:
    p1 = MagicMock(spec=IFinancialDataProvider)
    p1.provider_name = "binance"
    p1.supports_buy_sell_split = True
    p2 = _make_provider("yfinance")
    p2.supports_buy_sell_split = False

    fp = FallbackDataProvider([p1, p2])
    assert fp.supports_buy_sell_split is True
