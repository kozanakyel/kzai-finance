"""Offline contract tests for YFinanceDataProvider — no network, no cost.

These exist because a real bug shipped undetected: the provider called
``yf.download(multi_level_column=False)``, a kwarg that does not exist in the
yfinance API (the real name is ``multi_level_index``). Every call raised
TypeError, so the Binance -> yfinance fallback was silently dead. The network
tests missed it because they wrapped the call in ``except Exception: skip``.

The signature test below re-derives the valid kwarg set from
``inspect.signature(yf.download)``, so it also fails when a future yfinance
release renames or drops a parameter we rely on.
"""
from __future__ import annotations

import inspect
from datetime import datetime, timedelta

import pandas as pd
import pytest
import yfinance as yf

from core.interfaces.financial_data_provider import OHLCVBar
from infra.services.providers.yfinance_provider import YFinanceDataProvider

# Captured at import time, before any monkeypatch can replace yf.download.
_REAL_DOWNLOAD_PARAMS: set[str] = set(inspect.signature(yf.download).parameters)


def _fake_frame() -> pd.DataFrame:
    """Single-level-column frame, i.e. what multi_level_index=False returns."""
    index = pd.to_datetime(["2026-01-01", "2026-01-02"])
    return pd.DataFrame(
        {
            "Open": [100.0, 110.0],
            "High": [120.0, 130.0],
            "Low": [90.0, 105.0],
            "Close": [110.0, 125.0],
            "Volume": [1000.0, 2000.0],
        },
        index=index,
    )


@pytest.fixture
def download_calls(monkeypatch) -> list[dict]:
    """Replace yf.download with a recorder returning a fixed frame."""
    calls: list[dict] = []

    def _fake_download(*args, **kwargs):
        calls.append({"args": args, "kwargs": kwargs})
        return _fake_frame()

    monkeypatch.setattr(yf, "download", _fake_download)
    return calls


async def test_download_kwargs_exist_in_yfinance_signature(download_calls) -> None:
    """Every kwarg the provider passes must be a real yf.download parameter."""
    provider = YFinanceDataProvider()
    await provider.get_ohlcv("BTCUSDT", "1d", datetime(2026, 1, 1), datetime(2026, 1, 2))

    assert download_calls, "provider never called yf.download"
    unknown = set(download_calls[0]["kwargs"]) - _REAL_DOWNLOAD_PARAMS
    assert not unknown, (
        f"provider passes kwargs that yfinance {yf.__version__} does not accept: "
        f"{sorted(unknown)}"
    )


async def test_download_is_called_with_flat_columns(download_calls) -> None:
    """The row-mapping code reads row['Close'], so columns must not be multi-level."""
    provider = YFinanceDataProvider()
    await provider.get_ohlcv("BTCUSDT", "1d", datetime(2026, 1, 1))

    assert download_calls[0]["kwargs"].get("multi_level_index") is False


async def test_maps_frame_to_ohlcv_bars(download_calls) -> None:
    provider = YFinanceDataProvider()
    bars = await provider.get_ohlcv(
        "BTCUSDT", "1d", datetime(2026, 1, 1), datetime(2026, 1, 2)
    )

    assert len(bars) == 2
    assert all(isinstance(b, OHLCVBar) for b in bars)
    first = bars[0]
    assert first.open == pytest.approx(100.0)
    assert first.high == pytest.approx(120.0)
    assert first.low == pytest.approx(90.0)
    assert first.close == pytest.approx(110.0)
    assert first.volume == pytest.approx(1000.0)
    assert first.provider == "yfinance"
    # yfinance has no taker split — these must stay None, never faked.
    assert first.buy_volume is None
    assert first.sell_volume is None
    assert first.buy_sell_ratio is None


async def test_bars_sorted_ascending(download_calls) -> None:
    provider = YFinanceDataProvider()
    bars = await provider.get_ohlcv("BTCUSDT", "1d", datetime(2026, 1, 1))
    assert [b.timestamp for b in bars] == sorted(b.timestamp for b in bars)


async def test_empty_frame_returns_empty_list(monkeypatch) -> None:
    """No data must return [] so FallbackDataProvider tries the next source."""
    monkeypatch.setattr(yf, "download", lambda *a, **k: pd.DataFrame())
    provider = YFinanceDataProvider()
    assert await provider.get_ohlcv("BTCUSDT", "1d", datetime(2026, 1, 1)) == []


async def test_symbol_and_interval_are_translated(download_calls) -> None:
    provider = YFinanceDataProvider()
    await provider.get_ohlcv("ETHUSDT", "1h", datetime.utcnow() - timedelta(days=2))

    call = download_calls[0]["kwargs"]
    assert call["tickers"] == "ETH-USD"
    assert call["interval"] == "1h"
