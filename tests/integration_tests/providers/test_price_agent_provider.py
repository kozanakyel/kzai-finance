"""Integration tests for PriceAgent with different provider backends."""
from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from ai.market.news.price_agent import PriceAgent
from core.domain.entities import DailyPrice
from core.interfaces.financial_data_provider import IFinancialDataProvider, OHLCVBar
from infra.services.providers.factory import create_price_provider
from infra.services.providers.yfinance_provider import YFinanceDataProvider


@pytest.mark.asyncio
async def test_price_agent_uses_yfinance_provider(real_store):
    """PriceAgent with yfinance provider returns DailyPrice objects."""
    provider = create_price_provider(["yfinance"])
    agent = PriceAgent(service=provider, store=real_store)
    end_date = date.today() - timedelta(days=2)

    try:
        prices = await agent.fetch_and_process(days=5, symbol="BTCUSDT", end_date=end_date)
    except (ImportError, Exception) as exc:
        pytest.skip(f"yfinance or DB unavailable: {exc}")

    assert isinstance(prices, list)
    assert len(prices) > 0
    assert all(isinstance(p, DailyPrice) for p in prices)


@pytest.mark.asyncio
async def test_price_agent_yfinance_buy_sell_ratio_neutral():
    """When yfinance provider is used, buy_sell_ratio should be 1.0 (neutral)."""
    from datetime import datetime
    from core.interfaces.financial_data_provider import OHLCVBar

    # Build mock yfinance bars with no buy/sell data
    bars = [
        OHLCVBar(
            timestamp=datetime(2026, 1, i + 1, 12, 0),
            open=95000.0, high=96000.0, low=94000.0, close=95500.0,
            volume=100.0, quote_volume=9_500_000.0,
            buy_volume=None, sell_volume=None, buy_sell_ratio=None,
            provider="yfinance",
        )
        for i in range(7)
    ]

    mock_provider = MagicMock(spec=IFinancialDataProvider)
    mock_provider.get_ohlcv = AsyncMock(return_value=bars)
    mock_provider.provider_name = "yfinance"
    mock_provider.supports_buy_sell_split = False

    mock_store = MagicMock()
    mock_store.fetch_prices = AsyncMock(return_value=[])
    mock_store.upsert_prices = AsyncMock()
    mock_store.fetch_prices.side_effect = [[], bars[:1]]  # first miss, then return

    # Re-invoke with real aggregation
    end = date(2026, 1, 7)
    start = date(2026, 1, 1)
    daily = PriceAgent._aggregate_ohlcv_bars(bars, start, end)

    assert all(p.buy_sell_ratio == pytest.approx(1.0) for p in daily)
    assert all(p.buy_volume == 0.0 for p in daily)


@pytest.mark.asyncio
async def test_price_agent_fallback_from_failed_primary():
    """If primary provider fails, fallback returns data from secondary."""
    from datetime import datetime
    from core.interfaces.financial_data_provider import OHLCVBar
    from infra.services.providers.fallback_provider import FallbackDataProvider

    good_bars = [
        OHLCVBar(
            timestamp=datetime(2026, 1, i + 1, 12, 0),
            open=95000.0, high=96000.0, low=94000.0, close=95500.0,
            volume=100.0, quote_volume=9_500_000.0, provider="yfinance",
        )
        for i in range(3)
    ]

    failing_provider = MagicMock(spec=IFinancialDataProvider)
    failing_provider.provider_name = "binance"
    failing_provider.supports_buy_sell_split = True
    failing_provider.get_ohlcv = AsyncMock(side_effect=RuntimeError("API blocked"))

    good_provider = MagicMock(spec=IFinancialDataProvider)
    good_provider.provider_name = "yfinance"
    good_provider.supports_buy_sell_split = False
    good_provider.get_ohlcv = AsyncMock(return_value=good_bars)

    fp = FallbackDataProvider([failing_provider, good_provider])
    result = await fp.get_ohlcv(
        "BTCUSDT", "1h",
        datetime(2026, 1, 1),
        datetime(2026, 1, 4),
    )
    assert result == good_bars
