"""
Binance API Service using official python-binance library.
"""
from binance import Client
from config.settings import settings


class BinanceService:
    """Wrapper for Binance API using official python-binance library."""

    def __init__(self):
        self.client = Client(
            api_key=settings.binance_api_key,
            api_secret=settings.binance_secret_key
        )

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

    def get_historical_klines(self, symbol: str = "BTCUSDT", interval: str = "1h", start_str: str = "7 days ago UTC") -> list:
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
            start_str=start_str
        )
        return klines

    def get_current_price(self, symbol: str = "BTCUSDT") -> float:
        """Get current price for a symbol."""
        ticker = self.client.get_symbol_ticker(symbol=symbol)
        return float(ticker["price"])

    def get_24h_ticker(self, symbol: str = "BTCUSDT") -> dict:
        """Get 24hr price change statistics."""
        return self.client.get_ticker(symbol=symbol)
