"""Unit tests for the price provider factory."""
from __future__ import annotations

import pytest

from infra.services.providers.binance_provider import BinanceDataProvider
from infra.services.providers.ccxt_provider import CCXTDataProvider
from infra.services.providers.fallback_provider import FallbackDataProvider
from infra.services.providers.factory import create_price_provider
from infra.services.providers.yfinance_provider import YFinanceDataProvider


def test_single_binance_returns_binance_provider() -> None:
    p = create_price_provider(["binance"])
    assert isinstance(p, BinanceDataProvider)


def test_single_yfinance_returns_yfinance_provider() -> None:
    p = create_price_provider(["yfinance"])
    assert isinstance(p, YFinanceDataProvider)


def test_single_ccxt_returns_ccxt_provider() -> None:
    p = create_price_provider(["ccxt"])
    assert isinstance(p, CCXTDataProvider)
    assert p.provider_name == "ccxt_binance"


def test_ccxt_with_exchange_id() -> None:
    p = create_price_provider(["ccxt_kraken"])
    assert isinstance(p, CCXTDataProvider)
    assert p.provider_name == "ccxt_kraken"


def test_multiple_providers_returns_fallback() -> None:
    p = create_price_provider(["binance", "yfinance", "ccxt"])
    assert isinstance(p, FallbackDataProvider)
    assert "binance" in p.provider_name
    assert "yfinance" in p.provider_name


def test_empty_list_raises() -> None:
    with pytest.raises(ValueError):
        create_price_provider([])


def test_unknown_provider_raises() -> None:
    with pytest.raises(ValueError):
        create_price_provider(["unknown_exchange"])


def test_default_reads_from_settings() -> None:
    p = create_price_provider()
    # Default settings has ["binance", "yfinance", "ccxt"] → should be FallbackDataProvider
    assert isinstance(p, FallbackDataProvider)
