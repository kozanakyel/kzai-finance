"""Binance API service using official python-binance client."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Optional, Type

from binance import Client

from core.config.settings import settings


class BinanceService:
    def __init__(
        self
    ):
        self.client = Client(
            api_key=settings.binance_api_key,
            api_secret=settings.binance_secret_key,
        )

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

