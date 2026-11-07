"""Domain ↔ ORM mapping functions for DailyPrice / PriceORM."""
from __future__ import annotations

from app.infra.db.models import PriceORM
from app.market.models import DailyPrice


def orm_to_domain(row: PriceORM) -> DailyPrice:
    return DailyPrice(
        date=row.date,
        open=row.open,
        high=row.high,
        low=row.low,
        close=row.close,
        volume=row.volume,
        price_change_pct=row.price_change_pct,
        volatility=row.volatility,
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
        "price_change_pct": price.price_change_pct,
        "volatility": price.volatility,
    }
