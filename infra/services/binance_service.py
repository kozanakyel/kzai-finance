"""Binance API service using official python-binance client."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Optional, Type

from binance import Client

from core.config.settings import settings


class BinanceService:
    def __init__(
        self,
        disable_proxy: Optional[bool] = None,
        client_factory: Optional[Type[Client]] = None,
    ):
        _ = disable_proxy  # Backward-compat only; this project now ignores proxy env for Binance entirely.
        self.disable_proxy = False
        client_factory = client_factory or Client
        with _without_proxy_env():
            self.client = client_factory(
                api_key=settings.binance_api_key,
                api_secret=settings.binance_secret_key,
            )
        if hasattr(self.client, "session"):
            # Local project runs should talk to Binance directly; ignore host-level proxy env.
            self.client.session.trust_env = False
            self.client.session.proxies.clear()

    def get_connection_diagnostics(self) -> dict[str, Any]:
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
            "reason": "BinanceService uses a direct requests session and ignores proxy environment variables.",
        }

    def get_historical_klines(
        self,
        symbol: str = "BTCUSDT",
        interval: str = "1h",
        start_str: str = "7 days ago UTC",
        end_str: Optional[str] = None,
    ) -> list:
        return self.client.get_historical_klines(
            symbol=symbol,
            interval=interval,
            start_str=start_str,
            end_str=end_str,
        )


@contextmanager
def _without_proxy_env():
    proxy_keys = [
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
        "GIT_HTTP_PROXY",
        "GIT_HTTPS_PROXY",
        "git_http_proxy",
        "git_https_proxy",
    ]
    original = {key: os.environ.get(key) for key in proxy_keys}
    try:
        for key in proxy_keys:
            os.environ.pop(key, None)
        yield
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
