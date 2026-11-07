"""Price agent responsible for fetching and aggregating market candles."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Optional

from core.domain.entities import DailyPrice
from core.domain.repositories import IDataStore
from core.interfaces.financial_data_provider import IFinancialDataProvider, OHLCVBar
from infra.db.store import DataStore
from infra.libs.tracing import get_current_run_tree
from utils.logger import get_logger
from utils.symbols import normalize_symbol


class PriceAgent:
    def __init__(
        self,
        service: IFinancialDataProvider | None = None,
        store: IDataStore | None = None,
    ):
        if service is None:
            from infra.services.providers.factory import create_price_provider
            service = create_price_provider()
        self.service = service
        self.store = store or DataStore()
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
        await self.store.upsert_prices(normalized_symbol, daily_prices)
        return await self.store.fetch_prices(normalized_symbol, start_date, end_date)

    async def _spot_check(self, symbol: str, close: float) -> None:
        """A fallback served the data: compare its last close with the live CoinGecko price.

        Warns above 1% (``treg_prices.SPOT_CHECK_WARN_PCT``); never raises, never changes the bars.
        """
        try:
            from infra.services.providers.treg_prices import TREG_PRICE_TIMEOUT_S, spot_check_close
            from infra.services.treg_service import TregService

            await spot_check_close(TregService(timeout_s=TREG_PRICE_TIMEOUT_S), symbol, close)
        except Exception as exc:  # noqa: BLE001
            self._logger.warning("price_spot_check_skipped symbol=%s error=%r", symbol, exc)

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

    # ── Backward-compat alias ────────────────────────────────────────────────

    @staticmethod
    def _aggregate_klines(
        raw_klines: list,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        """Legacy helper kept for any direct callers outside the agent."""
        from infra.services.providers.binance_provider import BinanceDataProvider

        provider = BinanceDataProvider.__new__(BinanceDataProvider)
        bars = [provider._to_ohlcv_bar(k) for k in raw_klines]
        return PriceAgent._aggregate_ohlcv_bars(bars, start_date, end_date)
