"""PostgreSQL repository implementations."""
from __future__ import annotations

from datetime import date
from typing import Iterable

from sqlalchemy import and_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.calibration_record import CalibrationRunRecord
from core.domain.entities import DailyNewspaper, DailyPrice, DailySentiment, NewsItem
from core.domain.repositories import (
    ICalibrationRepository,
    INewsRepository,
    INewspaperRepository,
    IPriceRepository,
    ISentimentRepository,
    ISimulationRepository,
)
from core.domain.simulation_record import SimulationRunRecord
from core.exceptions.errors import NotFoundError
from infra.db.mappers import (
    calibration_mapper,
    news_mapper,
    newspaper_mapper,
    price_mapper,
    sentiment_mapper,
    simulation_mapper,
)
from infra.db.models import (
    CalibrationORM,
    DailyNewspaperORM,
    NewsORM,
    PriceORM,
    SentimentORM,
    SimulationORM,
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
                "buy_volume": stmt.excluded.buy_volume,
                "sell_volume": stmt.excluded.sell_volume,
                "price_change_pct": stmt.excluded.price_change_pct,
                "volatility": stmt.excluded.volatility,
                "buy_sell_ratio": stmt.excluded.buy_sell_ratio,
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


class NewsRepository(INewsRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[NewsItem]:
        stmt = (
            select(NewsORM)
            .where(
                and_(
                    NewsORM.symbol == symbol,
                    NewsORM.date >= start_date,
                    NewsORM.date <= end_date,
                )
            )
            .order_by(NewsORM.date.asc())
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return [news_mapper.orm_to_domain(row) for row in rows]

    async def upsert_many(self, symbol: str, news_items: Iterable[NewsItem]) -> None:
        rows = [news_mapper.domain_to_orm_dict(symbol, item) for item in news_items]
        if not rows:
            return

        stmt = insert(NewsORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[NewsORM.symbol, NewsORM.date],
            set_={"content": stmt.excluded.content},
        )
        await self._session.execute(stmt)

    async def fetch_by_date(self, symbol: str, target_date: date) -> NewsItem | None:
        stmt = select(NewsORM).where(
            and_(NewsORM.symbol == symbol, NewsORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return news_mapper.orm_to_domain(row) if row else None

    async def fetch_latest(self, symbol: str) -> NewsItem | None:
        stmt = (
            select(NewsORM)
            .where(NewsORM.symbol == symbol)
            .order_by(NewsORM.date.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return news_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[NewsItem]:
        stmt = (
            select(NewsORM)
            .where(NewsORM.symbol == symbol)
            .order_by(NewsORM.date.asc())
        )
        result = await self._session.execute(stmt)
        return [news_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        stmt = select(NewsORM).where(
            and_(NewsORM.symbol == symbol, NewsORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        if row is None:
            raise NotFoundError(f"News not found: {symbol}/{target_date}")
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
                "bitcoin_sentiment": stmt.excluded.bitcoin_sentiment,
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
    """Per-day newspaper table (plan 014) — mirrors `NewsRepository`."""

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
                "engine_version": stmt.excluded.engine_version,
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
                "ml_prediction": stmt.excluded.ml_prediction,
                "ml_confidence": stmt.excluded.ml_confidence,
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


class CalibrationRepository(ICalibrationRepository):
    """Append-only GA calibration log — same guarantees as `SimulationRepository`.

    Ordering is always `(calibration_date, generated_at)`; the conflict target is
    `run_id` alone, so re-persisting the same record is idempotent while a new
    calibration of the same day appends a second row.
    """

    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[CalibrationRunRecord]:
        stmt = (
            select(CalibrationORM)
            .where(
                and_(
                    CalibrationORM.symbol == symbol,
                    CalibrationORM.calibration_date >= start_date,
                    CalibrationORM.calibration_date <= end_date,
                )
            )
            .order_by(
                CalibrationORM.calibration_date.asc(),
                CalibrationORM.generated_at.asc(),
            )
        )
        result = await self._session.execute(stmt)
        return [calibration_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def upsert_many(self, records: Iterable[CalibrationRunRecord]) -> None:
        """Insert runs, updating only on an identical `run_id` (append-only log)."""
        rows = [calibration_mapper.domain_to_orm_dict(record) for record in records]
        if not rows:
            return

        stmt = insert(CalibrationORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[CalibrationORM.run_id],
            set_={
                "symbol": stmt.excluded.symbol,
                "calibration_date": stmt.excluded.calibration_date,
                "generated_at": stmt.excluded.generated_at,
                "calibrator_version": stmt.excluded.calibrator_version,
                "source": stmt.excluded.source,
                "window": stmt.excluded.window,
                "holdout": stmt.excluded.holdout,
                "closes_loaded": stmt.excluded.closes_loaded,
                "elapsed_seconds": stmt.excluded.elapsed_seconds,
                "ga_seed": stmt.excluded.ga_seed,
                "engine_seed": stmt.excluded.engine_seed,
                "best_fitness": stmt.excluded.best_fitness,
                "default_fitness": stmt.excluded.default_fitness,
                "calibrated_oos_fitness": stmt.excluded.calibrated_oos_fitness,
                "default_oos_fitness": stmt.excluded.default_oos_fitness,
                "verdict": stmt.excluded.verdict,
                "run_dir": stmt.excluded.run_dir,
                "best_params": stmt.excluded.best_params,
                "payload": stmt.excluded.payload,
            },
        )
        await self._session.execute(stmt)

    async def fetch_by_date(
        self,
        symbol: str,
        target_date: date,
    ) -> list[CalibrationRunRecord]:
        """All runs for that day, oldest first — a day may hold several."""
        stmt = (
            select(CalibrationORM)
            .where(
                and_(
                    CalibrationORM.symbol == symbol,
                    CalibrationORM.calibration_date == target_date,
                )
            )
            .order_by(CalibrationORM.generated_at.asc())
        )
        result = await self._session.execute(stmt)
        return [calibration_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def fetch_latest(self, symbol: str) -> CalibrationRunRecord | None:
        stmt = (
            select(CalibrationORM)
            .where(CalibrationORM.symbol == symbol)
            .order_by(
                CalibrationORM.calibration_date.desc(),
                CalibrationORM.generated_at.desc(),
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return calibration_mapper.orm_to_domain(row) if row else None

    async def fetch_latest_met(self, symbol: str) -> CalibrationRunRecord | None:
        """Newest MET run on real price data — the θ that daily flows adopt.

        None means default θ. Runs whose ``source`` starts with ``fake:`` are
        smoke/test artifacts calibrated against synthetic closes; adopting one
        in production would steer the daily forecast with a θ that never saw a
        real market, so they are excluded here no matter what their verdict says.
        """
        stmt = (
            select(CalibrationORM)
            .where(
                and_(
                    CalibrationORM.symbol == symbol,
                    CalibrationORM.verdict == "MET",
                    CalibrationORM.source.notlike("fake:%"),
                )
            )
            .order_by(
                CalibrationORM.calibration_date.desc(),
                CalibrationORM.generated_at.desc(),
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return calibration_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[CalibrationRunRecord]:
        stmt = (
            select(CalibrationORM)
            .where(CalibrationORM.symbol == symbol)
            .order_by(
                CalibrationORM.calibration_date.asc(),
                CalibrationORM.generated_at.asc(),
            )
        )
        result = await self._session.execute(stmt)
        return [calibration_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def list_symbols(self) -> list[str]:
        """Distinct symbols with at least one stored calibration, alphabetical."""
        stmt = (
            select(CalibrationORM.symbol).distinct().order_by(CalibrationORM.symbol.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        """Delete every run for that day.

        Only for test cleanup and explicit corrections — the log is append-only in
        normal operation.
        """
        stmt = select(CalibrationORM).where(
            and_(
                CalibrationORM.symbol == symbol,
                CalibrationORM.calibration_date == target_date,
            )
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        if not rows:
            raise NotFoundError(f"Calibration runs not found: {symbol}/{target_date}")
        for row in rows:
            await self._session.delete(row)
        await self._session.flush()
