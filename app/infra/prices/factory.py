"""Factory for constructing the configured price data provider chain."""
from __future__ import annotations

from app.market.prices.provider import IFinancialDataProvider
from app.shared.logger import get_logger

logger = get_logger(__name__)

TREG_PROVIDERS = ("treg_tiingo", "treg_twelvedata")


def create_price_provider(
    provider_order: list[str] | None = None,
) -> IFinancialDataProvider:
    """Build and return an IFinancialDataProvider based on ordered provider names.

    Args:
        provider_order: List of provider names in priority order.
            Supported values: "yfinance", "treg_tiingo", "treg_twelvedata",
            "coingecko", "binance" (= "ccxt_binance"), "ccxt" (or "ccxt_<exchange>").
            If None, reads from settings.price_provider_order.

    Returns:
        FallbackDataProvider wrapping the requested providers, or a single
        provider if only one name is given.

    The ``treg_*`` rungs need ``settings.treg_api_key``. When it is empty they are
    left out with one warning, so Yahoo (or whatever else is listed) runs alone.
    """
    from app.config.settings import settings

    if provider_order is None:
        provider_order = settings.price_provider_order

    providers: list[IFinancialDataProvider] = []
    treg_client = None
    treg_warned = False
    for name in provider_order:
        name_lower = name.strip().lower()
        if name_lower == "yfinance":
            from app.infra.prices.yfinance_provider import YFinanceDataProvider
            providers.append(YFinanceDataProvider())
        elif name_lower == "coingecko":
            from app.infra.prices.coingecko_provider import CoinGeckoDataProvider
            providers.append(CoinGeckoDataProvider())
        elif name_lower == "binance":
            from app.infra.prices.ccxt_provider import CCXTDataProvider
            providers.append(CCXTDataProvider(exchange_id="binance"))
        elif name_lower.startswith("ccxt"):
            # Support "ccxt" or "ccxt_binance" or "ccxt_kraken"
            parts = name_lower.split("_", 1)
            exchange_id = parts[1] if len(parts) > 1 else "binance"
            from app.infra.prices.ccxt_provider import CCXTDataProvider
            providers.append(CCXTDataProvider(exchange_id=exchange_id))
        elif name_lower in TREG_PROVIDERS:
            if not settings.treg_api_key:
                if not treg_warned:
                    logger.warning("price_provider_order lists %s but TREG_API_KEY is empty - "
                                   "running without the Treg fallbacks",
                                   ", ".join(n for n in provider_order if n.strip().lower() in TREG_PROVIDERS))
                    treg_warned = True
                continue
            if treg_client is None:
                from app.infra.prices.treg_prices import TREG_PRICE_TIMEOUT_S
                from app.infra.services.treg_service import TregService
                treg_client = TregService(timeout_s=TREG_PRICE_TIMEOUT_S)
            if name_lower == "treg_tiingo":
                from app.infra.prices.treg_tiingo_provider import (
                    TregTiingoCryptoProvider,
                )
                providers.append(TregTiingoCryptoProvider(treg_client))
            else:
                from app.infra.prices.treg_twelvedata_provider import (
                    TregTwelveDataProvider,
                )
                providers.append(TregTwelveDataProvider(treg_client))
        else:
            raise ValueError(f"Unknown price provider: {name!r}")

    if not providers:
        raise ValueError("No valid price providers configured in price_provider_order.")

    if len(providers) == 1:
        return providers[0]

    from app.infra.prices.fallback_provider import FallbackDataProvider
    return FallbackDataProvider(providers)
