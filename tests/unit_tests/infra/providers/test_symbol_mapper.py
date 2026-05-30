"""Unit tests for Binance ↔ Yahoo / CCXT symbol conversion helpers."""
from __future__ import annotations

import pytest

from core.interfaces.financial_data_provider import binance_to_ccxt, binance_to_yahoo


# ── Yahoo Finance mapping ─────────────────────────────────────────────────────

@pytest.mark.parametrize("binance, expected", [
    ("BTCUSDT", "BTC-USD"),
    ("ETHUSDT", "ETH-USD"),
    ("SOLUSDT", "SOL-USD"),
    ("BNBUSDT", "BNB-USD"),
    ("XRPUSDT", "XRP-USD"),
    ("ADAUSDT", "ADA-USD"),
    ("DOGEUSDT", "DOGE-USD"),
    ("AVAXUSDT", "AVAX-USD"),
    ("PAXGUSDT", "PAXG-USD"),
])
def test_known_binance_to_yahoo(binance: str, expected: str) -> None:
    assert binance_to_yahoo(binance) == expected


def test_unknown_usdt_pair_generic_conversion() -> None:
    assert binance_to_yahoo("ARBUSDT") == "ARB-USD"


def test_btc_base_pair_conversion() -> None:
    assert binance_to_yahoo("ETHBTC") == "ETH-BTC"


def test_fallback_unknown_pair_returns_as_is() -> None:
    assert binance_to_yahoo("WEIRDPAIR") == "WEIRDPAIR"


# ── CCXT mapping ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("binance, expected", [
    ("BTCUSDT", "BTC/USDT"),
    ("ETHUSDT", "ETH/USDT"),
    ("SOLUSDT", "SOL/USDT"),
    ("BNBUSDT", "BNB/USDT"),
    ("XRPUSDT", "XRP/USDT"),
])
def test_known_binance_to_ccxt(binance: str, expected: str) -> None:
    assert binance_to_ccxt(binance) == expected


def test_unknown_usdt_pair_ccxt_generic() -> None:
    assert binance_to_ccxt("ARBUSDT") == "ARB/USDT"


def test_btc_base_pair_ccxt() -> None:
    assert binance_to_ccxt("ETHBTC") == "ETH/BTC"
