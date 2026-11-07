"""Treg price fallbacks against the live gateway - network tier (``--run-net``).

Each run spends two of Tiingo's and Twelve Data's 20 free trial calls a day and one
$0.00025 rankings call; nothing else. Skipped when ``TREG_API_KEY`` is empty.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from core.config.settings import settings
from infra.services.providers.treg_prices import spot_check_close
from infra.services.providers.treg_tiingo_provider import TregTiingoCryptoProvider
from infra.services.providers.treg_twelvedata_provider import TregTwelveDataProvider
from infra.services.treg_service import TregService

pytestmark = pytest.mark.network


def _window() -> tuple[datetime, datetime]:
    end = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return end - timedelta(days=2), end


@pytest.fixture
def treg() -> TregService:
    if not settings.treg_api_key:
        pytest.skip("TREG_API_KEY is empty")
    return TregService(timeout_s=20)


async def test_tiingo_serves_hourly_btc_through_treg(treg):
    start, end = _window()
    bars = await TregTiingoCryptoProvider(treg).get_ohlcv("BTCUSDT", "1h", start, end)
    assert 40 <= len(bars) <= 48 and all(b.provider == "treg_tiingo" and b.close > 0 for b in bars)
    assert bars[0].timestamp >= start and bars[-1].timestamp < end


async def test_twelvedata_serves_daily_strk_through_treg(treg):
    start, end = _window()
    bars = await TregTwelveDataProvider(treg).get_ohlcv("STRKUSDT", "1d", start, end)
    assert len(bars) == 2 and all(b.provider == "treg_twelvedata" and b.close > 0 for b in bars)


async def test_spot_check_runs_against_the_live_rankings(treg):
    diff = await spot_check_close(treg, "ETHUSDT", 1.0)   # a $1 ETH close is ~100% off: must warn, not raise
    assert diff is not None and diff < -90
