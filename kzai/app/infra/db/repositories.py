"""PostgreSQL repository implementations."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable
from uuid import UUID

from sqlalchemy import and_, bindparam, select, text, update
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.anchors.models import Anchor, AnchorStarknet
from app.crowd.models import CrowdRunAudit, CrowdRunRecord
from app.crowd.ports import (
    ICrowdRunRepository,
    IPersonaRepository,
    ISimulationRepository,
)
from app.crowd.simulation_record import SimulationRunRecord
from app.infra.db.mappers import (
    anchor_mapper,
    anchor_starknet_mapper,
    crowd_mapper,
    newspaper_mapper,
    price_mapper,
    sentiment_mapper,
    simulation_mapper,
)
from app.infra.db.models import (
    AnchorORM,
    AnchorStarknetORM,
    CrowdRunAuditORM,
    CrowdRunORM,
    DailyNewspaperORM,
    NewspaperHeadlineORM,
    PersonaBeliefORM,
    PersonaDayORM,
    PersonaMessageORM,
    PersonaORM,
    PersonaRelationORM,
    PersonaStopViewORM,
    PersonaToolCallORM,
    PersonaWakeORM,
    PersonMemoryORM,
    PriceORM,
    SentimentORM,
    SimulationORM,
    SocietyMemoryORM,
)
from app.market.models import DailyNewspaper, DailyPrice, DailySentiment, NewspaperHeadline
from app.market.ports import (
    INewspaperRepository,
    IPriceRepository,
    ISentimentRepository,
)
from app.people.models import (
    Persona,
    PersonaBelief,
    PersonaDayRecord,
    PersonaStopView,
    PersonaToolCall,
    PersonMemory,
)
from app.shared.errors import NotFoundError
from app.society.models import (
    PersonaMessage,
    PersonaRelation,
    PersonaWake,
)


class PriceRepository(IPriceRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        stmt = (
            select(PriceORM)
            .where(
                and_(
                    PriceORM.symbol == symbol,
                    PriceORM.date >= start_date,
                    PriceORM.date <= end_date,
                )
            )
            .order_by(PriceORM.date.asc())
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return [price_mapper.orm_to_domain(row) for row in rows]

    async def upsert_many(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        rows = [price_mapper.domain_to_orm_dict(symbol, price) for price in prices]
        if not rows:
            return

        stmt = insert(PriceORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[PriceORM.symbol, PriceORM.date],
            set_={
                "open": stmt.excluded.open,
                "high": stmt.excluded.high,
                "low": stmt.excluded.low,
                "close": stmt.excluded.close,
                "volume": stmt.excluded.volume,
                "price_change_pct": stmt.excluded.price_change_pct,
                "volatility": stmt.excluded.volatility,
            },
        )
        await self._session.execute(stmt)

    async def fetch_by_date(self, symbol: str, target_date: date) -> DailyPrice | None:
        stmt = select(PriceORM).where(
            and_(PriceORM.symbol == symbol, PriceORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return price_mapper.orm_to_domain(row) if row else None

    async def fetch_latest(self, symbol: str) -> DailyPrice | None:
        stmt = (
            select(PriceORM)
            .where(PriceORM.symbol == symbol)
            .order_by(PriceORM.date.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return price_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[DailyPrice]:
        stmt = (
            select(PriceORM)
            .where(PriceORM.symbol == symbol)
            .order_by(PriceORM.date.asc())
        )
        result = await self._session.execute(stmt)
        return [price_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        stmt = select(PriceORM).where(
            and_(PriceORM.symbol == symbol, PriceORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        if row is None:
            raise NotFoundError(f"Price not found: {symbol}/{target_date}")
        await self._session.delete(row)
        await self._session.flush()


class SentimentRepository(ISentimentRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        stmt = (
            select(SentimentORM)
            .where(
                and_(
                    SentimentORM.symbol == symbol,
                    SentimentORM.date >= start_date,
                    SentimentORM.date <= end_date,
                )
            )
            .order_by(SentimentORM.date.asc())
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return [sentiment_mapper.orm_to_domain(row) for row in rows]

    async def upsert_many(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        rows = [sentiment_mapper.domain_to_orm_dict(symbol, s) for s in sentiments]
        if not rows:
            return

        stmt = insert(SentimentORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[SentimentORM.symbol, SentimentORM.date],
            set_={
                "politics_sentiment": stmt.excluded.politics_sentiment,
                "fed_sentiment": stmt.excluded.fed_sentiment,
                "trader_sentiment": stmt.excluded.trader_sentiment,
                "asset_sentiment": stmt.excluded.asset_sentiment,
                "overall_sentiment": stmt.excluded.overall_sentiment,
                "raw_news": stmt.excluded.raw_news,
                "explanation": stmt.excluded.explanation,
            },
        )
        await self._session.execute(stmt)

    async def fetch_by_date(self, symbol: str, target_date: date) -> DailySentiment | None:
        stmt = select(SentimentORM).where(
            and_(SentimentORM.symbol == symbol, SentimentORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return sentiment_mapper.orm_to_domain(row) if row else None

    async def fetch_latest(self, symbol: str) -> DailySentiment | None:
        stmt = (
            select(SentimentORM)
            .where(SentimentORM.symbol == symbol)
            .order_by(SentimentORM.date.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return sentiment_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[DailySentiment]:
        stmt = (
            select(SentimentORM)
            .where(SentimentORM.symbol == symbol)
            .order_by(SentimentORM.date.asc())
        )
        result = await self._session.execute(stmt)
        return [sentiment_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        stmt = select(SentimentORM).where(
            and_(SentimentORM.symbol == symbol, SentimentORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        if row is None:
            raise NotFoundError(f"Sentiment not found: {symbol}/{target_date}")
        await self._session.delete(row)
        await self._session.flush()


class NewspaperRepository(INewspaperRepository):
    """Per-day newspaper table — same upsert shape as prices/sentiments."""

    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyNewspaper]:
        stmt = (
            select(DailyNewspaperORM)
            .where(
                and_(
                    DailyNewspaperORM.symbol == symbol,
                    DailyNewspaperORM.date >= start_date,
                    DailyNewspaperORM.date <= end_date,
                )
            )
            .order_by(DailyNewspaperORM.date.asc())
        )
        result = await self._session.execute(stmt)
        return [newspaper_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def upsert_many(self, symbol: str, papers: Iterable[DailyNewspaper]) -> None:
        rows = [newspaper_mapper.domain_to_orm_dict(symbol, p) for p in papers]
        if not rows:
            return

        stmt = insert(DailyNewspaperORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[DailyNewspaperORM.symbol, DailyNewspaperORM.date],
            set_={
                "generated_at": stmt.excluded.generated_at,
                "digest": stmt.excluded.digest,
                "queries": stmt.excluded.queries,
                "payload": stmt.excluded.payload,
                "warnings": stmt.excluded.warnings,
                "sources_ok": stmt.excluded.sources_ok,
                "sources_total": stmt.excluded.sources_total,
            },
        )
        await self._session.execute(stmt)

    async def append_headlines(self, rows: Iterable[NewspaperHeadline]) -> None:
        values = [newspaper_mapper.headline_domain_to_orm_dict(r) for r in rows]
        if not values:
            return
        stmt = insert(NewspaperHeadlineORM).values(values)
        await self._session.execute(stmt.on_conflict_do_nothing(index_elements=[NewspaperHeadlineORM.id]))

    async def fetch_headlines(self, symbols: list[str], paper_date: date) -> list[NewspaperHeadline]:
        h, p = NewspaperHeadlineORM, DailyNewspaperORM
        stmt = (
            select(h)
            .join(p, and_(p.symbol == h.symbol, p.date == h.paper_date, p.generated_at == h.paper_generated_at))
            .where(and_(h.symbol.in_(symbols), h.paper_date == paper_date))
            .order_by(h.generated_at.asc())
        )
        result = await self._session.execute(stmt)
        return [newspaper_mapper.headline_orm_to_domain(r) for r in result.scalars().all()]

    async def fetch_by_date(self, symbol: str, target_date: date) -> DailyNewspaper | None:
        stmt = select(DailyNewspaperORM).where(
            and_(
                DailyNewspaperORM.symbol == symbol,
                DailyNewspaperORM.date == target_date,
            )
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return newspaper_mapper.orm_to_domain(row) if row else None

    async def fetch_latest(self, symbol: str) -> DailyNewspaper | None:
        stmt = (
            select(DailyNewspaperORM)
            .where(DailyNewspaperORM.symbol == symbol)
            .order_by(DailyNewspaperORM.date.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return newspaper_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[DailyNewspaper]:
        stmt = (
            select(DailyNewspaperORM)
            .where(DailyNewspaperORM.symbol == symbol)
            .order_by(DailyNewspaperORM.date.asc())
        )
        result = await self._session.execute(stmt)
        return [newspaper_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        stmt = select(DailyNewspaperORM).where(
            and_(
                DailyNewspaperORM.symbol == symbol,
                DailyNewspaperORM.date == target_date,
            )
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        if row is None:
            raise NotFoundError(f"Newspaper not found: {symbol}/{target_date}")
        await self._session.delete(row)
        await self._session.flush()


class SimulationRepository(ISimulationRepository):
    """Append-only run log.

    Ordering is always `(simulation_date, generated_at)` so multiple runs of the same
    day come back oldest-first and `fetch_latest` can pick the newest run of the
    newest day. The conflict target is `run_id` alone (see `upsert_many`).
    """

    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[SimulationRunRecord]:
        stmt = (
            select(SimulationORM)
            .where(
                and_(
                    SimulationORM.symbol == symbol,
                    SimulationORM.simulation_date >= start_date,
                    SimulationORM.simulation_date <= end_date,
                )
            )
            .order_by(
                SimulationORM.simulation_date.asc(),
                SimulationORM.generated_at.asc(),
            )
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return [simulation_mapper.orm_to_domain(row) for row in rows]

    async def upsert_many(self, records: Iterable[SimulationRunRecord]) -> None:
        """Insert runs, updating only on an identical `run_id`.

        The conflict target is `run_id` and nothing else: re-persisting the same
        record object is idempotent, while a genuinely new run of an
        already-simulated day inserts a second row instead of overwriting the first.
        """
        rows = [simulation_mapper.domain_to_orm_dict(record) for record in records]
        if not rows:
            return

        stmt = insert(SimulationORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[SimulationORM.run_id],
            set_={
                "symbol": stmt.excluded.symbol,
                "simulation_date": stmt.excluded.simulation_date,
                "generated_at": stmt.excluded.generated_at,
                "final_short_term_bias": stmt.excluded.final_short_term_bias,
                "final_medium_term_bias": stmt.excluded.final_medium_term_bias,
                "final_confidence": stmt.excluded.final_confidence,
                "total_buy_pressure": stmt.excluded.total_buy_pressure,
                "total_sell_pressure": stmt.excluded.total_sell_pressure,
                "total_hold_percentage": stmt.excluded.total_hold_percentage,
                "weighted_capital_flow": stmt.excluded.weighted_capital_flow,
                "dominant_emotion": stmt.excluded.dominant_emotion,
                "net_market_bias": stmt.excluded.net_market_bias,
                "herding_intensity": stmt.excluded.herding_intensity,
                "herding_direction": stmt.excluded.herding_direction,
                "capital_weighted_herding": stmt.excluded.capital_weighted_herding,
                "latest_price": stmt.excluded.latest_price,
                "payload": stmt.excluded.payload,
            },
        )
        await self._session.execute(stmt)

    async def fetch_by_date(
        self,
        symbol: str,
        target_date: date,
    ) -> list[SimulationRunRecord]:
        """All runs for that day, oldest first — a day may hold several."""
        stmt = (
            select(SimulationORM)
            .where(
                and_(
                    SimulationORM.symbol == symbol,
                    SimulationORM.simulation_date == target_date,
                )
            )
            .order_by(SimulationORM.generated_at.asc())
        )
        result = await self._session.execute(stmt)
        return [simulation_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def fetch_latest(self, symbol: str) -> SimulationRunRecord | None:
        stmt = (
            select(SimulationORM)
            .where(SimulationORM.symbol == symbol)
            .order_by(
                SimulationORM.simulation_date.desc(),
                SimulationORM.generated_at.desc(),
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return simulation_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[SimulationRunRecord]:
        stmt = (
            select(SimulationORM)
            .where(SimulationORM.symbol == symbol)
            .order_by(
                SimulationORM.simulation_date.asc(),
                SimulationORM.generated_at.asc(),
            )
        )
        result = await self._session.execute(stmt)
        return [simulation_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def list_symbols(self) -> list[str]:
        """Distinct symbols with at least one stored run, alphabetical."""
        stmt = select(SimulationORM.symbol).distinct().order_by(SimulationORM.symbol.asc())
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        """Delete every run for that day.

        Only for test cleanup and explicit corrections — the log is append-only in
        normal operation.
        """
        stmt = select(SimulationORM).where(
            and_(
                SimulationORM.symbol == symbol,
                SimulationORM.simulation_date == target_date,
            )
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        if not rows:
            raise NotFoundError(f"Simulation runs not found: {symbol}/{target_date}")
        for row in rows:
            await self._session.delete(row)
        await self._session.flush()


# ── the ledgered crowd ────────────────────────────────────────────


class PersonaRepository(IPersonaRepository):
    """Per-population upsert table: a population is generated once and reused."""

    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_population(self, population_id: str) -> list[Persona]:
        stmt = (
            select(PersonaORM)
            .where(PersonaORM.population_id == population_id)
            .order_by(PersonaORM.archetype.asc(), PersonaORM.persona_code.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.persona_orm_to_domain(r) for r in result.scalars().all()]

    async def upsert_many(self, personas: Iterable[Persona]) -> None:
        rows = [crowd_mapper.persona_domain_to_orm_dict(p) for p in personas]
        if not rows:
            return
        stmt = insert(PersonaORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[PersonaORM.population_id, PersonaORM.persona_code],
            set_={
                k: getattr(stmt.excluded, k)
                for k in rows[0].keys()
                if k not in ("population_id", "persona_code")
            },
        )
        await self._session.execute(stmt)

    async def list_populations(self, symbol: str) -> list[str]:
        # Since 0018 a population is not tied to a symbol: every stored population is listed.
        stmt = (
            select(PersonaORM.population_id)
            .distinct()
            .order_by(PersonaORM.population_id.asc())
        )
        result = await self._session.execute(stmt)
        return [row[0] for row in result.all()]


class CrowdRunRepository(ICrowdRunRepository):
    """Append-only run log plus its per-persona rows. Conflict target is the UUID."""

    def __init__(self, session: AsyncSession):
        self._session = session

    async def append_run(
        self, run: CrowdRunRecord, persona_days: Iterable[PersonaDayRecord]
    ) -> None:
        run_stmt = insert(CrowdRunORM).values([crowd_mapper.crowd_run_domain_to_orm_dict(run)])
        run_stmt = run_stmt.on_conflict_do_nothing(index_elements=[CrowdRunORM.run_id])
        await self._session.execute(run_stmt)
        rows = [crowd_mapper.persona_day_domain_to_orm_dict(d) for d in persona_days]
        if rows:
            day_stmt = insert(PersonaDayORM).values(rows)
            day_stmt = day_stmt.on_conflict_do_nothing(index_elements=[PersonaDayORM.id])
            await self._session.execute(day_stmt)

    async def fetch_runs(
        self,
        population_id: str,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[CrowdRunRecord]:
        stmt = (
            select(CrowdRunORM)
            .where(
                and_(
                    CrowdRunORM.population_id == population_id,
                    CrowdRunORM.symbol == symbol,
                    CrowdRunORM.simulation_date >= start_date,
                    CrowdRunORM.simulation_date <= end_date,
                )
            )
            .order_by(CrowdRunORM.simulation_date.asc(), CrowdRunORM.generated_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.crowd_run_orm_to_domain(r) for r in result.scalars().all()]

    async def fetch_all_runs(self, population_id: str, symbol: str) -> list[CrowdRunRecord]:
        stmt = (
            select(CrowdRunORM)
            .where(
                and_(
                    CrowdRunORM.population_id == population_id,
                    CrowdRunORM.symbol == symbol,
                )
            )
            .order_by(CrowdRunORM.simulation_date.asc(), CrowdRunORM.generated_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.crowd_run_orm_to_domain(r) for r in result.scalars().all()]

    async def fetch_persona_days(self, run_id: UUID) -> list[PersonaDayRecord]:
        stmt = (
            select(PersonaDayORM)
            .where(PersonaDayORM.run_id == run_id)
            .order_by(PersonaDayORM.persona_code.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.persona_day_orm_to_domain(r) for r in result.scalars().all()]

    async def fetch_latest_states(
        self,
        population_id: str,
        symbol: str,
        before_date: date,
    ) -> dict[str, PersonaDayRecord]:
        """Each persona's newest row strictly before ``before_date``.

        The newest run of the newest day wins, so a day that was run twice hands
        the *later* run's wallets forward — the same "latest run per day" policy
        the evaluator applies.
        """
        stmt = (
            select(PersonaDayORM, CrowdRunORM.generated_at)
            .join(CrowdRunORM, CrowdRunORM.run_id == PersonaDayORM.run_id)
            .where(
                and_(
                    PersonaDayORM.population_id == population_id,
                    PersonaDayORM.symbol == symbol,
                    PersonaDayORM.simulation_date < before_date,
                )
            )
            .order_by(PersonaDayORM.simulation_date.asc(), CrowdRunORM.generated_at.asc())
        )
        result = await self._session.execute(stmt)
        latest: dict[str, PersonaDayRecord] = {}
        best: dict[str, tuple[date, datetime]] = {}
        for row, generated_at in result.all():
            key = (row.simulation_date, generated_at)
            if row.persona_code not in best or key >= best[row.persona_code]:
                best[row.persona_code] = key
                latest[row.persona_code] = crowd_mapper.persona_day_orm_to_domain(row)
        return latest

    async def fetch_days_for_population(
        self, population_id: str, symbol: str
    ) -> list[PersonaDayRecord]:
        stmt = (
            select(PersonaDayORM)
            .where(
                and_(
                    PersonaDayORM.population_id == population_id,
                    PersonaDayORM.symbol == symbol,
                )
            )
            .order_by(PersonaDayORM.simulation_date.asc(), PersonaDayORM.persona_code.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.persona_day_orm_to_domain(r) for r in result.scalars().all()]

    async def upsert_audit(self, audit: CrowdRunAudit) -> None:
        """The audit is recomputable, so a second write of the same run replaces it."""
        row = crowd_mapper.crowd_run_audit_domain_to_orm_dict(audit)
        stmt = insert(CrowdRunAuditORM).values([row])
        stmt = stmt.on_conflict_do_update(
            index_elements=[CrowdRunAuditORM.run_id, CrowdRunAuditORM.rule_version],
            set_={k: getattr(stmt.excluded, k) for k in row if k not in ("run_id", "rule_version")},
        )
        await self._session.execute(stmt)

    async def fetch_audits(
        self,
        population_id: str,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[CrowdRunAudit]:
        stmt = (
            select(CrowdRunAuditORM)
            .where(
                and_(
                    CrowdRunAuditORM.population_id == population_id,
                    CrowdRunAuditORM.symbol == symbol,
                    CrowdRunAuditORM.simulation_date >= start_date,
                    CrowdRunAuditORM.simulation_date <= end_date,
                )
            )
            .order_by(CrowdRunAuditORM.simulation_date.asc(), CrowdRunAuditORM.computed_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.crowd_run_audit_orm_to_domain(r) for r in result.scalars().all()]

    # ── persona_tool_calls ───────────────────────────────

    async def append_tool_calls(self, calls: Iterable[PersonaToolCall]) -> None:
        rows = [crowd_mapper.tool_call_domain_to_orm_dict(c) for c in calls]
        if not rows:
            return
        stmt = insert(PersonaToolCallORM).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=[PersonaToolCallORM.id])
        await self._session.execute(stmt)

    async def fetch_tool_calls(self, population_id: str, symbol: str, day: date) -> list[PersonaToolCall]:
        stmt = (
            select(PersonaToolCallORM)
            .where(
                and_(
                    PersonaToolCallORM.population_id == population_id,
                    PersonaToolCallORM.symbol == symbol,
                    PersonaToolCallORM.simulation_date == day,
                )
            )
            .order_by(PersonaToolCallORM.called_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.tool_call_orm_to_domain(r) for r in result.scalars().all()]

    # ── persona_wakes ────────────────────────────────

    async def append_wakes(self, wakes: Iterable[PersonaWake]) -> None:
        rows = [crowd_mapper.wake_domain_to_orm_dict(w) for w in wakes]
        if not rows:
            return
        stmt = insert(PersonaWakeORM).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=[PersonaWakeORM.id])
        await self._session.execute(stmt)

    async def fetch_wakes(self, population_id: str, symbol: str, day: date) -> list[PersonaWake]:
        stmt = (
            select(PersonaWakeORM)
            .where(
                and_(
                    PersonaWakeORM.population_id == population_id,
                    PersonaWakeORM.symbol == symbol,
                    PersonaWakeORM.simulation_date == day,
                )
            )
            .order_by(PersonaWakeORM.slot.asc(), PersonaWakeORM.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.wake_orm_to_domain(r) for r in result.scalars().all()]

    # ── person_memories ──────────────────────────────

    async def append_memories(self, memories: Iterable[PersonMemory]) -> None:
        rows = [crowd_mapper.memory_domain_to_orm_dict(m) for m in memories]
        if not rows:
            return
        stmt = insert(PersonMemoryORM).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=[PersonMemoryORM.id])
        await self._session.execute(stmt)

    async def fetch_memories(self, population_id: str, symbol: str, end_date: date) -> list[PersonMemory]:
        stmt = (
            select(PersonMemoryORM)
            .where(
                and_(
                    PersonMemoryORM.population_id == population_id,
                    PersonMemoryORM.symbol == symbol,
                    PersonMemoryORM.period_end <= end_date,
                )
            )
            .order_by(PersonMemoryORM.period_end.asc(), PersonMemoryORM.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.memory_orm_to_domain(r) for r in result.scalars().all()]

    # ── persona_relations ────────────────────────────

    async def append_relations(self, relations: Iterable[PersonaRelation]) -> None:
        rows = [crowd_mapper.relation_domain_to_orm_dict(r) for r in relations]
        if not rows:
            return
        stmt = insert(PersonaRelationORM).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=[PersonaRelationORM.id])
        await self._session.execute(stmt)

    async def fetch_relations(self, population_id: str, symbol: str, end_date: date) -> list[PersonaRelation]:
        stmt = (
            select(PersonaRelationORM)
            .where(
                and_(
                    PersonaRelationORM.population_id == population_id,
                    PersonaRelationORM.symbol == symbol,
                    PersonaRelationORM.simulation_date <= end_date,
                )
            )
            .order_by(PersonaRelationORM.simulation_date.asc(), PersonaRelationORM.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.relation_orm_to_domain(r) for r in result.scalars().all()]

    # ── persona_stop_views ───────────────────────────────

    async def append_stop_views(self, views: Iterable[PersonaStopView]) -> None:
        rows = [crowd_mapper.stop_view_domain_to_orm_dict(v) for v in views]
        if not rows:
            return
        stmt = insert(PersonaStopViewORM).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=[PersonaStopViewORM.id])
        await self._session.execute(stmt)

    async def fetch_stop_views(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaStopView]:
        stmt = (
            select(PersonaStopViewORM)
            .where(
                and_(
                    PersonaStopViewORM.population_id == population_id,
                    PersonaStopViewORM.symbol == symbol,
                    PersonaStopViewORM.simulation_date >= start_date,
                    PersonaStopViewORM.simulation_date <= end_date,
                )
            )
            .order_by(PersonaStopViewORM.simulation_date.asc(), PersonaStopViewORM.persona_code.asc(),
                      PersonaStopViewORM.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.stop_view_orm_to_domain(r) for r in result.scalars().all()]

    # ── persona_messages ─────────────────────────────────

    async def append_messages(self, messages: Iterable[PersonaMessage]) -> None:
        rows = [crowd_mapper.message_domain_to_orm_dict(m) for m in messages]
        if not rows:
            return
        stmt = insert(PersonaMessageORM).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=[PersonaMessageORM.id])
        await self._session.execute(stmt)

    async def fetch_messages(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaMessage]:
        stmt = (
            select(PersonaMessageORM)
            .where(
                and_(
                    PersonaMessageORM.population_id == population_id,
                    PersonaMessageORM.symbol == symbol,
                    PersonaMessageORM.simulation_date >= start_date,
                    PersonaMessageORM.simulation_date <= end_date,
                )
            )
            .order_by(PersonaMessageORM.simulation_date.asc(), PersonaMessageORM.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.message_orm_to_domain(r) for r in result.scalars().all()]

    # ── beliefs, append-only ──────────────────────────────

    async def append_beliefs(self, beliefs: Iterable[PersonaBelief]) -> None:
        rows = [crowd_mapper.belief_domain_to_orm_dict(b) for b in beliefs]
        if not rows:
            return
        stmt = insert(PersonaBeliefORM).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=[PersonaBeliefORM.id])
        await self._session.execute(stmt)

    async def fetch_beliefs(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaBelief]:
        stmt = (
            select(PersonaBeliefORM)
            .where(
                and_(
                    PersonaBeliefORM.population_id == population_id,
                    PersonaBeliefORM.symbol == symbol,
                    PersonaBeliefORM.simulation_date >= start_date,
                    PersonaBeliefORM.simulation_date <= end_date,
                )
            )
            .order_by(PersonaBeliefORM.simulation_date.asc(), PersonaBeliefORM.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return [crowd_mapper.belief_orm_to_domain(r) for r in result.scalars().all()]

    async def fetch_latest_beliefs(self, population_id: str, symbol: str) -> dict[str, list[PersonaBelief]]:
        """The rows of each person's newest reflection date (a reflection is one to three rows)."""
        stmt = (
            select(PersonaBeliefORM)
            .where(and_(PersonaBeliefORM.population_id == population_id, PersonaBeliefORM.symbol == symbol))
            .order_by(PersonaBeliefORM.simulation_date.asc(), PersonaBeliefORM.created_at.asc())
        )
        result = await self._session.execute(stmt)
        latest: dict[str, list[PersonaBelief]] = {}
        for row in result.scalars().all():
            b = crowd_mapper.belief_orm_to_domain(row)
            current = latest.get(b.persona_code)
            if current and current[0].simulation_date == b.simulation_date:
                current.append(b)
            else:
                latest[b.persona_code] = [b]
        return latest


class AnchorRepository:
    """The anchor chain of a crowd, and the stored rows of a day that an anchor fingerprints."""

    # Keyed by (population_id, symbol, simulation_date): everything written for a crowd day.
    DAY_TABLES = (
        CrowdRunORM, CrowdRunAuditORM, PersonaDayORM, PersonaMessageORM, PersonaWakeORM,
        PersonaToolCallORM, PersonaBeliefORM, PersonaRelationORM, PersonaStopViewORM,
    )
    # Keyed by a period, not a day: they belong to the day of the run that wrote them.
    RUN_TABLES = (PersonMemoryORM, SocietyMemoryORM)

    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_chain(self, population_id: str, symbol: str) -> list[Anchor]:
        stmt = (
            select(AnchorORM)
            .where(and_(AnchorORM.population_id == population_id, AnchorORM.symbol == symbol))
            .order_by(AnchorORM.day.asc())
        )
        result = await self._session.execute(stmt)
        return [anchor_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def append(self, anchors: Iterable[Anchor]) -> None:
        """Append-only: a row that exists is never touched, so its hashes cannot be rewritten here."""
        rows = [anchor_mapper.domain_to_orm_dict(a) for a in anchors]
        if not rows:
            return
        stmt = insert(AnchorORM).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=[AnchorORM.symbol, AnchorORM.population_id, AnchorORM.day])
        await self._session.execute(stmt)

    async def set_proof(self, anchor: Anchor) -> None:
        """The only update the table takes: the proof columns of one row."""
        stmt = (
            update(AnchorORM)
            .where(and_(AnchorORM.symbol == anchor.symbol, AnchorORM.population_id == anchor.population_id,
                        AnchorORM.day == anchor.day))
            .values(ots_proof=anchor.ots_proof, ots_status=anchor.ots_status,
                    ots_upgraded_at=anchor.ots_upgraded_at, bitcoin_height=anchor.bitcoin_height)
        )
        await self._session.execute(stmt)

    async def fetch_day_columns(self) -> dict[str, list[str]]:
        """``{table name: [column name]}`` as the database has them now, which is what an
        anchor written now covers. Asked of the catalog, not of the ORM, so a column the
        code does not map is still fingerprinted."""
        stmt = text(
            "select table_name, column_name from information_schema.columns "
            "where table_schema = current_schema() and table_name in :tables"
        ).bindparams(bindparam("tables", expanding=True))
        tables = [m.__tablename__ for m in (*self.DAY_TABLES, *self.RUN_TABLES)]
        columns: dict[str, list[str]] = {}
        for table, column in (await self._session.execute(stmt, {"tables": tables})).all():
            columns.setdefault(table, []).append(column)
        return columns

    async def fetch_day_rows(self, population_id: str, symbol: str, day: date) -> dict[str, list[dict[str, Any]]]:
        """``{table name: [row]}`` for one crowd day: every run of the day, its audits, the
        people's rows, messages, wake-ups, tool calls, beliefs, follow changes and stop views
        dated that day, and the memories the day's runs wrote. Each row is Postgres' own ``to_jsonb(row)``:
        every column the table has, in one rendering that does not depend on this code.
        Unordered; the hash orders them and keeps the columns its manifest names."""
        same_day = "population_id = :population_id and symbol = :symbol and simulation_date = :day"
        of_the_days_runs = f"run_id in (select run_id from {CrowdRunORM.__tablename__} where {same_day})"
        params = {"population_id": population_id, "symbol": symbol, "day": day}
        # A float prints with as many digits as this setting says, and a server or a role can
        # change it (Supabase ran with 0). Pin it for this transaction so a day always hashes
        # the same: 1 is Postgres' own default, the shortest text that reads back exactly.
        await self._session.execute(text("set local extra_float_digits = 1"))
        rows: dict[str, list[dict[str, Any]]] = {}
        for models, where in ((self.DAY_TABLES, same_day), (self.RUN_TABLES, of_the_days_runs)):
            for model in models:
                table = model.__tablename__                    # one of the constants above, never input
                stmt = text(f"select to_jsonb(t) as row from {table} t where {where}").columns(row=JSONB)
                rows[table] = list((await self._session.execute(stmt, params)).scalars().all())
        return rows


class AnchorStarknetRepository:
    """SealRegistry publish attempts. Upserts by (symbol, population_id, day, network)."""

    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_chain(self, population_id: str, symbol: str, network: str) -> list[AnchorStarknet]:
        stmt = (
            select(AnchorStarknetORM)
            .where(
                and_(
                    AnchorStarknetORM.population_id == population_id,
                    AnchorStarknetORM.symbol == symbol,
                    AnchorStarknetORM.network == network,
                )
            )
            .order_by(AnchorStarknetORM.day.asc())
        )
        result = await self._session.execute(stmt)
        return [anchor_starknet_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def upsert(self, row: AnchorStarknet) -> None:
        payload = anchor_starknet_mapper.domain_to_orm_dict(row)
        payload["updated_at"] = datetime.utcnow()
        stmt = insert(AnchorStarknetORM).values([payload])
        stmt = stmt.on_conflict_do_update(
            index_elements=[
                AnchorStarknetORM.symbol,
                AnchorStarknetORM.population_id,
                AnchorStarknetORM.day,
                AnchorStarknetORM.network,
            ],
            set_={
                "chain_root": stmt.excluded.chain_root,  # pragma: allowlist secret
                "contract_address": stmt.excluded.contract_address,
                "tx_hash": stmt.excluded.tx_hash,
                "status": stmt.excluded.status,
                "error": stmt.excluded.error,
                "updated_at": stmt.excluded.updated_at,
            },
        )
        await self._session.execute(stmt)
