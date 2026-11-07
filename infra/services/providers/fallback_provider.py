"""Fallback provider — tries a list of providers in order, returns first success."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from core.exceptions.errors import ExternalAPIError
from core.interfaces.financial_data_provider import IFinancialDataProvider, OHLCVBar
from infra.libs.logger import get_logger

logger = get_logger("infra.services.providers.fallback")


class FallbackDataProvider(IFinancialDataProvider):
    """Tries each provider in order. Falls back on exception or empty result.

    Usage:
        provider = FallbackDataProvider([
            BinanceDataProvider(),
            YFinanceDataProvider(),
            CCXTDataProvider(),
        ])
    """

    def __init__(self, providers: list[IFinancialDataProvider]) -> None:
        if not providers:
            raise ValueError("FallbackDataProvider requires at least one provider.")
        self._providers = providers

    @property
    def provider_name(self) -> str:
        return "fallback[" + ",".join(p.provider_name for p in self._providers) + "]"

    def normalize_symbol(self, symbol: str) -> str:
        return self._providers[0].normalize_symbol(symbol)

    async def get_ohlcv(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: Optional[datetime] = None,
    ) -> list[OHLCVBar]:
        last_error: Exception | None = None
        for provider in self._providers:
            try:
                bars = await provider.get_ohlcv(symbol, interval, start, end)
                if bars:
                    logger.info(
                        "price_provider_success provider=%s symbol=%s bars=%d",
                        provider.provider_name,
                        symbol,
                        len(bars),
                    )
                    if provider is not self._providers[0]:
                        logger.warning(
                            "price_provider_fallback_served provider=%s primary=%s symbol=%s",
                            provider.provider_name, self._providers[0].provider_name, symbol,
                        )
                    return bars
                logger.warning(
                    "price_provider_empty provider=%s symbol=%s — trying next",
                    provider.provider_name,
                    symbol,
                )
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "price_provider_failed provider=%s symbol=%s error=%r — trying next",
                    provider.provider_name,
                    symbol,
                    exc,
                )
        raise ExternalAPIError(
            f"All price data providers failed for {symbol}. Last error: {last_error!r}"
        )
