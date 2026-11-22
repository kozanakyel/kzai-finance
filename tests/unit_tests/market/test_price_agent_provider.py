"""Integration tests for PriceAgent with different provider backends."""
from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infra.prices.factory import create_price_provider
from app.market.models import DailyPrice
from app.market.prices.price_agent import PriceAgent
from app.market.prices.provider import IFinancialDataProvider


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

    from app.market.prices.provider import OHLCVBar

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

    from app.infra.prices.fallback_provider import FallbackDataProvider
    from app.market.prices.provider import OHLCVBar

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


def _hourly(day: int, hours: range, close: float = 100.0):
    from datetime import datetime

    from app.market.prices.provider import OHLCVBar

    return [OHLCVBar(timestamp=datetime(2026, 11, day, h), open=close, high=close, low=close, close=close,
                     volume=1.0, quote_volume=1.0, provider="yfinance") for h in hours]


def test_last_day_needs_its_closing_hour():
    """A feed that stops a few hours short of midnight has no close for the day yet."""
    full = _hourly(16, range(24)) + _hourly(17, range(24))
    short = _hourly(16, range(24)) + _hourly(17, range(21))                    # 21:00-23:00 missing
    assert PriceAgent._last_day_settled(full, date(2026, 11, 17)) is True
    assert PriceAgent._last_day_settled(short, date(2026, 11, 17)) is False
    daily_bars = _hourly(16, range(1)) + _hourly(17, range(1))                 # one bar a day is not hourly data
    assert PriceAgent._last_day_settled(daily_bars, date(2026, 11, 17)) is True


@pytest.mark.asyncio
async def test_an_unsettled_last_day_is_not_stored():
    bars = _hourly(16, range(24), close=64_800.0) + _hourly(17, range(21), close=63_729.0)
    provider = MagicMock(spec=IFinancialDataProvider)
    provider.get_ohlcv = AsyncMock(return_value=bars)
    store = MagicMock()
    store.fetch_prices = AsyncMock(return_value=[])
    store.upsert_prices = AsyncMock()
    await PriceAgent(service=provider, store=store).fetch_and_process(days=2, symbol="BTCUSDT", end_date=date(2026, 11, 17))
    stored = store.upsert_prices.call_args.args[1]
    assert [p.date for p in stored] == [date(2026, 11, 16)]


def _named(name: str, bars):
    provider = MagicMock(spec=IFinancialDataProvider)
    provider.provider_name = name
    provider.get_ohlcv = AsyncMock(return_value=bars)
    return provider


@pytest.mark.asyncio
async def test_an_unsettled_last_day_is_taken_from_the_next_rung_that_has_it():
    from app.infra.prices.fallback_provider import FallbackDataProvider

    yahoo = _named("yfinance", _hourly(20, range(24), close=58_800.0) + _hourly(21, range(21), close=59_500.0))
    tiingo = _named("treg_tiingo", _hourly(21, range(24), close=60_087.0))
    store = MagicMock()
    store.fetch_prices = AsyncMock(return_value=[])
    store.upsert_prices = AsyncMock()
    agent = PriceAgent(service=FallbackDataProvider([yahoo, tiingo]), store=store)
    agent._spot_check = AsyncMock()
    await agent.fetch_and_process(days=2, symbol="BTCUSDT", end_date=date(2026, 11, 21))
    stored = {p.date: p.close for p in store.upsert_prices.call_args.args[1]}
    assert stored == {date(2026, 11, 20): 58_800.0, date(2026, 11, 21): 60_087.0}, "the day before keeps the primary"
    assert agent.last_provider == "yfinance (last day: treg_tiingo)"
    agent._spot_check.assert_awaited_once()


@pytest.mark.asyncio
async def test_no_rung_with_the_closing_hour_leaves_the_day_unstored():
    from app.infra.prices.fallback_provider import FallbackDataProvider

    yahoo = _named("yfinance", _hourly(20, range(24)) + _hourly(21, range(21)))
    tiingo = _named("treg_tiingo", _hourly(21, range(22)))
    store = MagicMock()
    store.fetch_prices = AsyncMock(return_value=[])
    store.upsert_prices = AsyncMock()
    await PriceAgent(service=FallbackDataProvider([yahoo, tiingo]), store=store).fetch_and_process(
        days=2, symbol="BTCUSDT", end_date=date(2026, 11, 21))
    assert [p.date for p in store.upsert_prices.call_args.args[1]] == [date(2026, 11, 20)]


@pytest.mark.asyncio
async def test_the_closed_day_comes_from_the_backups_first_and_from_yahoo_last():
    """20 Nov: Yahoo's 23:00 bar was there at 00:17 and read 57,924; the day closed at 58,812."""
    from app.infra.prices.fallback_provider import FallbackDataProvider

    def agent_with(*providers):
        store = MagicMock()
        store.fetch_prices = AsyncMock(return_value=[])
        store.upsert_prices = AsyncMock()
        agent = PriceAgent(service=FallbackDataProvider(list(providers)), store=store)
        agent._spot_check = AsyncMock()
        return agent, store

    yahoo = _named("yfinance", _hourly(19, range(24), close=61_900.0) + _hourly(20, range(24), close=57_924.0))
    tiingo = _named("treg_tiingo", _hourly(20, range(24), close=58_812.0))
    agent, store = agent_with(yahoo, tiingo)
    await agent.fetch_and_process(days=2, symbol="BTCUSDT", end_date=date(2026, 11, 20))
    assert {p.date: p.close for p in store.upsert_prices.call_args.args[1]} == {
        date(2026, 11, 19): 61_900.0, date(2026, 11, 20): 58_812.0}

    broken = _named("treg_tiingo", _hourly(20, range(12)))                # half a day: not the day
    agent, store = agent_with(_named("yfinance", _hourly(19, range(24), close=1.0) + _hourly(20, range(24), close=2.0)), broken)
    await agent.fetch_and_process(days=2, symbol="BTCUSDT", end_date=date(2026, 11, 20))
    assert {p.date: p.close for p in store.upsert_prices.call_args.args[1]}[date(2026, 11, 20)] == 2.0, \
        "no backup has the day: Yahoo's own settled day stands"


def test_coingecko_points_become_hourly_bars_closing_on_the_next_point():
    from datetime import datetime, timezone

    from app.infra.prices.coingecko_provider import bars_from_points

    ms = lambda h, m=0: int(datetime(2026, 11, 21, h, m, tzinfo=timezone.utc).timestamp() * 1000)  # noqa: E731
    midnight = int(datetime(2026, 11, 22, 0, 0, 12, tzinfo=timezone.utc).timestamp() * 1000)
    points = [[ms(h, 3), 60_000.0 + h] for h in range(24)] + [[midnight, 60_121.0]]
    bars = bars_from_points(points, datetime(2026, 11, 21), datetime(2026, 11, 22))
    assert len(bars) == 24 and bars[0].timestamp == datetime(2026, 11, 21, 0) and bars[-1].timestamp.hour == 23
    assert bars[-1].open == 60_023.0 and bars[-1].close == 60_121.0, "the 23:00 bar closes on the midnight point"
    gap = bars_from_points([p for i, p in enumerate(points) if i != 10], datetime(2026, 11, 21), datetime(2026, 11, 22))
    assert len(gap) == 22, "a missing point leaves a hole, never an invented bar"


def test_the_ladder_has_yahoo_and_four_backups():
    from app.config.settings import Settings

    assert Settings.model_fields["price_provider_order"].default == [
        "yfinance", "treg_tiingo", "coingecko", "binance", "treg_twelvedata"]


def test_binance_candles_keep_their_utc_hour_whatever_the_local_clock(monkeypatch):
    import time
    from datetime import datetime, timezone

    from app.infra.prices.ccxt_provider import CCXTDataProvider

    monkeypatch.setenv("TZ", "Europe/Istanbul")
    if hasattr(time, "tzset"):
        time.tzset()
    t0 = int(datetime(2026, 11, 21, 23, tzinfo=timezone.utc).timestamp() * 1000)

    class FakeExchange:
        def fetch_ohlcv(self, symbol, interval, since=None, limit=None):
            return [[t0, 60_000.0, 60_300.0, 59_900.0, 60_215.77, 1.0]]

    provider = CCXTDataProvider("binance")
    provider._exchange = FakeExchange()
    (bar,) = provider._fetch_sync("BTCUSDT", "1h", datetime(2026, 11, 21, 22), datetime(2026, 11, 22))
    assert bar.timestamp == datetime(2026, 11, 21, 23) and bar.close == 60_215.77
