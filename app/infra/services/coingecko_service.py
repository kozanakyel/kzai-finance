"""CoinGecko's public search: a name or ticker to a coin id. Only ``assets-register`` calls it."""
from __future__ import annotations

from typing import Optional

import httpx
from pydantic import BaseModel

from app.config.settings import settings

SEARCH_URL = "https://api.coingecko.com/api/v3/search"


class CoinMatch(BaseModel):
    coingecko_id: str
    name: str
    symbol: str


async def search_coin(ticker: str, transport: Optional[httpx.AsyncBaseTransport] = None) -> Optional[CoinMatch]:
    """The top-ranked coin whose ticker is exactly ``ticker``; None when there is none."""
    headers = {"x-cg-demo-api-key": settings.coingecko_api_key} if settings.coingecko_api_key else {}
    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        response = await client.get(SEARCH_URL, params={"query": ticker}, headers=headers)
    response.raise_for_status()
    for coin in response.json().get("coins", []):
        if str(coin.get("symbol", "")).upper() == ticker.upper():
            return CoinMatch(coingecko_id=coin["id"], name=coin["name"], symbol=coin["symbol"])
    return None


__all__ = ["CoinMatch", "search_coin"]
