"""
Binance API Service using official python-binance library.
"""
from __future__ import annotations

import os
from typing import Any, Dict, Optional, Type

from binance import Client

from config.settings import settings


class BinanceService:
    """Wrapper for Binance API using official python-binance library."""

    def __init__(
        self,
        disable_proxy: Optional[bool] = None,
        client_factory: Optional[Type[Client]] = None,
    ):
        self.disable_proxy = self._resolve_disable_proxy(disable_proxy)
        client_factory = client_factory or Client
        self.client = client_factory(
            api_key=settings.binance_api_key,
            api_secret=settings.binance_secret_key,
            requests_params=self._build_requests_params()
        )

    def _resolve_disable_proxy(self, disable_proxy: Optional[bool]) -> bool:
        if disable_proxy is not None:
            return disable_proxy
        return os.getenv("BINANCE_DISABLE_PROXY", "").lower() in {"1", "true", "yes"}

    def _build_requests_params(self) -> Optional[Dict[str, Any]]:
        if not self.disable_proxy:
            return None
        return {
            "proxies": {
                "http": None,
                "https": None,
            }
        }

    def get_connection_diagnostics(self) -> Dict[str, Any]:
        proxy_vars = {
            "HTTP_PROXY": os.getenv("HTTP_PROXY"),
            "HTTPS_PROXY": os.getenv("HTTPS_PROXY"),
            "NO_PROXY": os.getenv("NO_PROXY"),
            "http_proxy": os.getenv("http_proxy"),
            "https_proxy": os.getenv("https_proxy"),
            "no_proxy": os.getenv("no_proxy"),
        }
        active_proxy_vars = {key: value for key, value in proxy_vars.items() if value}
        return {
            "disable_proxy": self.disable_proxy,
            "proxy_environment": active_proxy_vars,
            "reason": (
                "Proxy environment variables are set. "
                "The Binance client uses requests, which honors these proxies and can "
                "receive a 403 from the proxy instead of Binance."
                if active_proxy_vars
                else "No proxy environment variables detected."
            ),
        }

    def get_klines(self, symbol: str = "BTCUSDT", interval: str = "1h", limit: int = 168) -> list:
        """
        Fetch kline/candlestick data.

        Args:
            symbol: Trading pair (default: BTCUSDT)
            interval: Kline interval (default: 1h)
            limit: Number of klines to fetch (default: 168 = 7 days * 24 hours)

        Returns:
            List of klines, each containing:
            [open_time, open, high, low, close, volume, close_time,
             quote_volume, trades, taker_buy_base, taker_buy_quote, ignore]
        """
        klines = self.client.get_klines(
            symbol=symbol,
            interval=interval,
            limit=limit
        )
        return klines

    def get_historical_klines(
        self,
        symbol: str = "BTCUSDT",
        interval: str = "1h",
        start_str: str = "7 days ago UTC",
        end_str: Optional[str] = None,
    ) -> list:
        """
        Fetch historical klines using date string.

        Args:
            symbol: Trading pair
            interval: Kline interval
            start_str: Start time as string (e.g., "7 days ago UTC")

        Returns:
            List of historical klines
        """
        klines = self.client.get_historical_klines(
            symbol=symbol,
            interval=interval,
            start_str=start_str,
            end_str=end_str,
        )
        return klines

    def get_current_price(self, symbol: str = "BTCUSDT") -> float:
        """Get current price for a symbol."""
        ticker = self.client.get_symbol_ticker(symbol=symbol)
        return float(ticker["price"])

    def get_24h_ticker(self, symbol: str = "BTCUSDT") -> dict:
        """Get 24hr price change statistics."""
        return self.client.get_ticker(symbol=symbol)
