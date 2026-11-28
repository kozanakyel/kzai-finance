"""
Symbol and asset helpers for exchange/API integrations.
"""
from __future__ import annotations


def normalize_symbol(symbol: str, quote: str = "USDT") -> str:
    """
    Normalize a symbol to a standard trading pair (e.g., BTC -> BTCUSDT).

    Args:
        symbol: Raw symbol input (BTC, ETH, BTCUSDT, etc.)
        quote: Quote currency to append if missing (default: USDT)

    Returns:
        Normalized trading pair symbol.
    """
    cleaned = symbol.strip().upper()
    if cleaned.endswith(quote):
        return cleaned
    return f"{cleaned}{quote}"


def symbol_to_asset(symbol: str, quote: str = "USDT") -> str:
    """
    Convert a trading pair symbol to its base asset (e.g., BTCUSDT -> BTC).

    Args:
        symbol: Trading pair symbol.
        quote: Quote currency used in the symbol.

    Returns:
        Base asset ticker.
    """
    cleaned = symbol.strip().upper()
    if cleaned.endswith(quote):
        return cleaned[: -len(quote)]
    return cleaned
