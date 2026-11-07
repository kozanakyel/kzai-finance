"""Unit tests for the price provider factory.
"""
from __future__ import annotations

import pytest

from app.infra.prices.ccxt_provider import CCXTDataProvider
from app.infra.prices.fallback_provider import FallbackDataProvider
from app.infra.prices.factory import create_price_provider
from app.infra.prices.yfinance_provider import YFinanceDataProvider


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
    p = create_price_provider(["yfinance", "ccxt"])
    assert isinstance(p, FallbackDataProvider)
    assert "yfinance" in p.provider_name
    assert "ccxt" in p.provider_name


def test_empty_list_raises() -> None:
    with pytest.raises(ValueError):
        create_price_provider([])


def test_unknown_provider_raises() -> None:
    with pytest.raises(ValueError):
        create_price_provider(["unknown_exchange"])
