"""Price agent responsible for fetching and aggregating market candles."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from app.infra.services.tracing import get_current_run_tree
from app.market.models import DailyPrice
from app.market.ports import IMarketStore
from app.market.prices.provider import IFinancialDataProvider, OHLCVBar
from app.shared.logger import get_logger
from app.shared.symbols import normalize_symbol


class PriceAgent:
    def __init__(
        self,
        service: IFinancialDataProvider | None = None,
        store: IMarketStore | None = None,
    ):
        if service is None:
            from app.infra.prices.factory import create_price_provider
            service = create_price_provider()
        self.service = service
        if store is None:
            from app.infra.db.store import DataStore
            store = DataStore()
        self.store = store
        self._logger = get_logger("ai.market.news.price")
        # Which provider served the last fetch ("cache" when nothing was fetched).
        self.last_provider: str | None = None

    async def fetch_and_process(
        self,
        days: int = 7,
        symbol: str = "BTCUSDT",
        end_date: date | None = None,
    ) -> list[DailyPrice]:
        end_date = end_date or date.today()
        start_date = end_date - timedelta(days=days - 1)
        normalized_symbol = normalize_symbol(symbol)

        cached = await self.store.fetch_prices(normalized_symbol, start_date, end_date)
        if len(cached) == days:
            self.last_provider = "cache"
            self._logger.info(
                "cache_hit prices symbol=%s start=%s end=%s count=%d",
                normalized_symbol,
                start_date,
                end_date,
                len(cached),
            )
            return cached

        self._logger.info(
            "cache_miss prices symbol=%s start=%s end=%s cached=%d",
            normalized_symbol,
            start_date,
            end_date,
            len(cached),
        )

        start_dt = datetime(start_date.year, start_date.month, start_date.day)
        end_dt = datetime(
            (end_date + timedelta(days=1)).year,
            (end_date + timedelta(days=1)).month,
            (end_date + timedelta(days=1)).day,
        )

        ohlcv_bars = await self.service.get_ohlcv(
            symbol=normalized_symbol,
            interval="1h",
            start=start_dt,
            end=end_dt,
        )
        self.last_provider = ohlcv_bars[-1].provider if ohlcv_bars else None
        self._logger.info("prices_served_by provider=%s symbol=%s bars=%d",
                          self.last_provider, normalized_symbol, len(ohlcv_bars))
        span = get_current_run_tree()
        if span is not None:
            span.add_metadata({"price_provider": self.last_provider, "price_bars": len(ohlcv_bars)})
        if self.last_provider and self.last_provider.startswith("treg_"):
            await self._spot_check(normalized_symbol, ohlcv_bars[-1].close)
        daily_prices = self._aggregate_ohlcv_bars(ohlcv_bars, start_date, end_date)
        day_closed = end_date < datetime.now(timezone.utc).date()      # an open day has no closing bar yet
        if day_closed and not self._whole_day(ohlcv_bars, end_date):
            # The rung that served the window does not have the whole closed day (its 00:00 and
            # 23:00 bars): the day comes from the next rung of the ladder that has it, and stays
            # unstored when none has it, so the run waits for the next attempt. Yahoo, last on the
            # ladder since 22 Nov, stopped at 20:00 for 21 Nov even at 01:17 UTC.
            served_by = self.last_provider
            last = max((b.timestamp for b in ohlcv_bars if b.timestamp.date() == end_date), default=None)
            self._logger.warning("prices_last_day_unsettled symbol=%s date=%s last_bar=%s provider=%s",
                                 normalized_symbol, end_date, last, served_by)
            daily_prices = [p for p in daily_prices if p.date != end_date]
            settled = await self._last_day_from_next_rung(normalized_symbol, end_date, served_by)
            if settled is not None:
                daily_prices.append(settled)
        # A stored day is never written again: it is the price the crowd ran on, and the record
        # stays as it was (owner, 2026-11-22). Only days the table does not have yet are added.
        stored = {p.date for p in cached}
        await self.store.upsert_prices(normalized_symbol, [p for p in daily_prices if p.date not in stored])
        return await self.store.fetch_prices(normalized_symbol, start_date, end_date)

    async def _last_day_from_next_rung(self, symbol: str, day: date, served_by: str | None) -> DailyPrice | None:
        """``day`` from the first other provider of the ladder that has its 23:00 UTC bar, or None.

        Only that day is taken from it; the days before keep the primary's bars."""
        providers = [p for p in getattr(self.service, "_providers", []) if p.provider_name != served_by]
        for provider in providers:
            try:
                bars = await provider.get_ohlcv(symbol=symbol, interval="1h", start=datetime(day.year, day.month, day.day)
                                                - timedelta(days=1), end=datetime(day.year, day.month, day.day) + timedelta(days=1))
            except Exception as exc:  # noqa: BLE001 - a rung that fails is a rung that has nothing
                self._logger.warning("prices_last_day_rung_failed provider=%s date=%s: %r", provider.provider_name, day, exc)
                continue
            mine = [b for b in bars if b.timestamp.date() == day]
            if not {0, 23} <= {b.timestamp.hour for b in mine}:          # the whole day: its open and its close
                self._logger.warning("prices_last_day_rung_unsettled provider=%s date=%s bars=%d",
                                     provider.provider_name, day, len(mine))
                continue
            (price,) = self._aggregate_ohlcv_bars(mine, day, day)
            self.last_provider = f"{served_by} (last day: {provider.provider_name})"
            self._logger.info("prices_last_day_from provider=%s date=%s close=%.2f", provider.provider_name, day, price.close)
            if provider.provider_name.startswith("treg_"):
                await self._spot_check(symbol, price.close)
            return price
        return None

    async def _spot_check(self, symbol: str, close: float) -> None:
        """A fallback served the data: compare its last close with the live CoinGecko price.

        Warns above 1% (``treg_prices.SPOT_CHECK_WARN_PCT``); never raises, never changes the bars.
        """
        try:
            from app.infra.prices.treg_prices import (
                TREG_PRICE_TIMEOUT_S,
                spot_check_close,
            )
            from app.infra.services.treg_service import TregService

            await spot_check_close(TregService(timeout_s=TREG_PRICE_TIMEOUT_S), symbol, close)
        except Exception as exc:  # noqa: BLE001
            self._logger.warning("price_spot_check_skipped symbol=%s error=%r", symbol, exc)

    @staticmethod
    def _whole_day(bars: list[OHLCVBar], day: date) -> bool:
        """The bars hold ``day`` from its 00:00 to its 23:00 UTC hour."""
        return {0, 23} <= {b.timestamp.hour for b in bars if b.timestamp.date() == day}

    @staticmethod
    def _last_day_settled(bars: list[OHLCVBar], end_date: date) -> bool:
        """Whether ``end_date`` has its closing bar.

        Hourly data (some day in the window has 20 or more bars) must reach the 23:00 UTC bar
        on ``end_date``; a feed that lags at the day boundary stops a few hours short. Data that
        is not hourly, or has no bar for the day at all, is not judged here.
        """
        per_day: dict[date, list[OHLCVBar]] = defaultdict(list)
        for bar in bars:
            per_day[bar.timestamp.date()].append(bar)
        last_day = per_day.get(end_date)
        if not last_day or max(len(v) for v in per_day.values()) < 20:
            return True
        return max(b.timestamp.hour for b in last_day) >= 23

    @staticmethod
    def _aggregate_ohlcv_bars(
        bars: list[OHLCVBar],
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        """Aggregate hourly OHLCVBar list into daily DailyPrice objects."""
        daily_groups: dict[date, list[OHLCVBar]] = defaultdict(list)
        for bar in bars:
            bar_date = bar.timestamp.date()
            if start_date <= bar_date <= end_date:
                daily_groups[bar_date].append(bar)

        daily_prices: list[DailyPrice] = []
        for day, day_bars in sorted(daily_groups.items()):
            total_volume = sum(b.volume for b in day_bars)

            opening_price = day_bars[0].open
            closing_price = day_bars[-1].close
            high = max(b.high for b in day_bars)
            low = min(b.low for b in day_bars)

            daily_prices.append(
                DailyPrice(
                    date=day,
                    open=opening_price,
                    high=high,
                    low=low,
                    close=closing_price,
                    volume=total_volume,
                    price_change_pct=(
                        ((closing_price - opening_price) / opening_price) * 100
                        if opening_price > 0
                        else 0.0
                    ),
                    volatility=(
                        ((high - low) / opening_price) * 100
                        if opening_price > 0
                        else 0.0
                    ),
                )
            )

        return daily_prices

