"""Domain ↔ ORM mapping functions for NewsItem / NewsORM."""
from __future__ import annotations

from core.domain.entities import NewsItem
from infra.db.models import NewsORM


def orm_to_domain(row: NewsORM) -> NewsItem:
    return NewsItem(date=row.date, content=row.content)


def domain_to_orm_dict(symbol: str, item: NewsItem) -> dict:
    return {
        "symbol": symbol,
        "date": item.date,
        "content": item.content,
    }
