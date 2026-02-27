"""Domain ↔ ORM mapping functions for DailyPrice / PriceORM."""
from __future__ import annotations

from core.domain.entities import DailyPrice
from infra.db.models import PriceORM


def orm_to_domain(row: PriceORM) -> DailyPrice:
    return DailyPrice(
        date=row.date,
        open=row.open,
        high=row.high,
        low=row.low,
        close=row.close,
        volume=row.volume,
        buy_volume=row.buy_volume,
        sell_volume=row.sell_volume,
        price_change_pct=row.price_change_pct,
        volatility=row.volatility,
        buy_sell_ratio=row.buy_sell_ratio,
    )


def domain_to_orm_dict(symbol: str, price: DailyPrice) -> dict:
    return {
        "symbol": symbol,
        "date": price.date,
        "open": price.open,
        "high": price.high,
        "low": price.low,
        "close": price.close,
        "volume": price.volume,
        "buy_volume": price.buy_volume,
        "sell_volume": price.sell_volume,
        "price_change_pct": price.price_change_pct,
        "volatility": price.volatility,
        "buy_sell_ratio": price.buy_sell_ratio,
    }
