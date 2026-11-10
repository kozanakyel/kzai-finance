"""Domain ↔ ORM mapping for DailyNewspaper / DailyNewspaperORM."""
from __future__ import annotations

from app.infra.db.models import DailyNewspaperORM, NewspaperHeadlineORM
from app.market.models import DailyNewspaper, NewspaperHeadline


def orm_to_domain(row: DailyNewspaperORM) -> DailyNewspaper:
    return DailyNewspaper(
        date=row.date,
        generated_at=row.generated_at,
        digest=row.digest or {},
        queries=row.queries or {},
        payload=row.payload or {},
        warnings=row.warnings or [],
        sources_ok=row.sources_ok,
        sources_total=row.sources_total,
    )


def domain_to_orm_dict(symbol: str, paper: DailyNewspaper) -> dict:
    return {
        "symbol": symbol,
        "date": paper.date,
        "generated_at": paper.generated_at,
        "digest": paper.digest,
        "queries": paper.queries,
        "payload": paper.payload,
        "warnings": paper.warnings,
        "sources_ok": paper.sources_ok,
        "sources_total": paper.sources_total,
    }


def headline_orm_to_domain(row: NewspaperHeadlineORM) -> NewspaperHeadline:
    return NewspaperHeadline(
        id=row.id, symbol=row.symbol, paper_date=row.paper_date, section=row.section, headline=row.headline,
        deck=row.deck, warning=row.warning, paper_generated_at=row.paper_generated_at, model=row.model,
        prompt_version=row.prompt_version, cost_usd=row.cost_usd, source=row.source, generated_at=row.generated_at,
    )


def headline_domain_to_orm_dict(h: NewspaperHeadline) -> dict:
    return h.model_dump()
