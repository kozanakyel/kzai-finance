import asyncio
import os
import sys
from pathlib import Path
import pytest
from datetime import date, timedelta


from infra.services.binance_service import BinanceService


@pytest.mark.asyncio
async def test_binance_client():
    end_date = date.today()
    days = 7
    
    service = BinanceService()
    klines = service.get_historical_klines(
        symbol="BTCUSDT",
        interval="1h",
        start_str=(end_date - timedelta(days=days - 1)).isoformat(),
        end_str=end_date.isoformat(),
    )
    assert isinstance(klines, list)
    assert len(klines) > 0
    print(f"Fetched {len(klines)} klines. Sample: {klines[0]}")
