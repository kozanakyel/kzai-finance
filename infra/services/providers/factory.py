"""Factory for constructing the configured price data provider chain."""
from __future__ import annotations

from core.interfaces.financial_data_provider import IFinancialDataProvider


def create_price_provider(
    provider_order: list[str] | None = None,
) -> IFinancialDataProvider:
    """Build and return an IFinancialDataProvider based on ordered provider names.

    Args:
        provider_order: List of provider names in priority order.
            Supported values: "binance", "yfinance", "ccxt".
            If None, reads from settings.price_provider_order.

    Returns:
        FallbackDataProvider wrapping the requested providers, or a single
        provider if only one name is given.
    """
    if provider_order is None:
        from core.config.settings import settings
        provider_order = settings.price_provider_order

    providers: list[IFinancialDataProvider] = []
    for name in provider_order:
        name_lower = name.strip().lower()
        if name_lower == "binance":
            from infra.services.providers.binance_provider import BinanceDataProvider
            providers.append(BinanceDataProvider())
        elif name_lower == "yfinance":
            from infra.services.providers.yfinance_provider import YFinanceDataProvider
            providers.append(YFinanceDataProvider())
        elif name_lower.startswith("ccxt"):
            # Support "ccxt" or "ccxt_binance" or "ccxt_kraken"
            parts = name_lower.split("_", 1)
            exchange_id = parts[1] if len(parts) > 1 else "binance"
            from infra.services.providers.ccxt_provider import CCXTDataProvider
            providers.append(CCXTDataProvider(exchange_id=exchange_id))
        else:
            raise ValueError(f"Unknown price provider: {name!r}")

    if not providers:
        raise ValueError("No valid price providers configured in price_provider_order.")

    if len(providers) == 1:
        return providers[0]

    from infra.services.providers.fallback_provider import FallbackDataProvider
    return FallbackDataProvider(providers)
