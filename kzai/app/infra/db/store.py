"""Datastore facade built on top of SQLAlchemy UoW."""
from __future__ import annotations

from datetime import date
from typing import Any, Iterable
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine

from app.anchors.models import Anchor, AnchorStarknet
from app.anchors.ports import IAnchorStarknetStore, IAnchorStore
from app.config.settings import settings
from app.crowd.models import CrowdRunAudit, CrowdRunRecord
from app.crowd.ports import IDataStore
from app.crowd.simulation_record import SimulationRunRecord
from app.infra.db.base import Base
from app.infra.db.session import engine
from app.infra.db.uow import SqlAlchemyUnitOfWork
from app.infra.llm.recorder import Call
from app.infra.model_inputs import store as model_inputs
from app.market.models import DailyNewspaper, DailyPrice, DailySentiment, NewspaperHeadline
from app.people.models import (
    Persona,
    PersonaBelief,
    PersonaDayRecord,
    PersonaStopView,
    PersonaToolCall,
    PersonMemory,
)
from app.shared.logger import get_logger
from app.society.models import (
    PersonaMessage,
    PersonaRelation,
    PersonaWake,
)


class DataStore(IDataStore, IAnchorStore, IAnchorStarknetStore):
    def __init__(self, uow_factory=SqlAlchemyUnitOfWork, db_engine: AsyncEngine = engine):
        self.uow_factory = uow_factory
        self.engine = db_engine
        self._initialized = False  # pragma: allowlist secret
        self._logger = get_logger("app.infra.db.store")

    async def initialize(self, create_tables: bool = True) -> None:
        """Make any table the models have and the database lacks. The read-only API passes
        ``create_tables=False``: its database role can only SELECT, and the jobs make the tables."""  # pragma: allowlist secret
        if create_tables:
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        self._initialized = True
        self._logger.info("db_init backend=postgresql url=%s", self.engine.url)

    async def _ensure_initialized(self) -> None:
        if not self._initialized:
            await self.initialize()

    async def fetch_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.prices is not None
            rows = await uow.prices.fetch_range(symbol, start_date, end_date)
        return rows

    async def upsert_prices(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        await self._ensure_initialized()
        items = list(prices)
        async with self.uow_factory() as uow:
            assert uow.prices is not None
            await uow.prices.upsert_many(symbol, items)

    async def fetch_sentiments(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.sentiments is not None
            rows = await uow.sentiments.fetch_range(symbol, start_date, end_date)
        return rows

    async def upsert_sentiments(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        await self._ensure_initialized()
        items = list(sentiments)
        async with self.uow_factory() as uow:
            assert uow.sentiments is not None
            await uow.sentiments.upsert_many(symbol, items)

    async def upsert_newspapers(
        self,
        symbol: str,
        papers: Iterable[DailyNewspaper],
    ) -> None:
        await self._ensure_initialized()
        items = list(papers)
        async with self.uow_factory() as uow:
            assert uow.newspapers is not None
            await uow.newspapers.upsert_many(symbol, items)

    async def fetch_newspapers(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
        editions: bool = True,
    ) -> list[DailyNewspaper]:
        """A coin's papers. With ``editions`` (every reader) each day is the global edition
        merged with the coin's desk; ``editions=False`` returns the stored rows as they are  # pragma: allowlist secret
        (the newspaper chain, which writes them)."""
        from app.market.newspaper.sections import GLOBAL_SYMBOL, merge_rows

        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.newspapers is not None
            rows = await uow.newspapers.fetch_range(symbol, start_date, end_date)
            if not editions or symbol == GLOBAL_SYMBOL:
                return rows
            globals_ = await uow.newspapers.fetch_range(GLOBAL_SYMBOL, start_date, end_date)
        return merge_rows(symbol, rows, globals_)

    async def append_newspaper_headlines(self, rows: Iterable[NewspaperHeadline]) -> None:
        await self._ensure_initialized()
        items = list(rows)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.newspapers is not None
            await uow.newspapers.append_headlines(items)

    async def fetch_newspaper_headlines(self, symbol: str, paper_date: date) -> list[NewspaperHeadline]:
        from app.market.newspaper.sections import GLOBAL_SYMBOL

        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.newspapers is not None
            return await uow.newspapers.fetch_headlines(sorted({GLOBAL_SYMBOL, symbol}), paper_date)

    async def upsert_simulations(
        self,
        records: Iterable[SimulationRunRecord],
    ) -> None:
        await self._ensure_initialized()
        items = list(records)
        async with self.uow_factory() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many(items)

    async def fetch_simulations(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[SimulationRunRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.simulations is not None
            rows = await uow.simulations.fetch_range(symbol, start_date, end_date)
        return rows

    async def fetch_all_simulations(self, symbol: str) -> list[SimulationRunRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.simulations is not None
            rows = await uow.simulations.fetch_all(symbol)
        return rows

    async def list_simulation_symbols(self) -> list[str]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.simulations is not None
            symbols = await uow.simulations.list_symbols()
        return symbols

    async def fetch_all_prices(self, symbol: str) -> list[DailyPrice]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.prices is not None
            rows = await uow.prices.fetch_all(symbol)
        return rows

    # ── the ledgered crowd ────────────────────────────────────────

    async def fetch_personas(self, population_id: str) -> list[Persona]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.personas is not None
            rows = await uow.personas.fetch_population(population_id)
        return rows

    async def upsert_personas(self, personas: Iterable[Persona]) -> None:
        await self._ensure_initialized()
        items = list(personas)
        async with self.uow_factory() as uow:
            assert uow.personas is not None
            await uow.personas.upsert_many(items)

    async def list_populations(self, symbol: str) -> list[str]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.personas is not None
            rows = await uow.personas.list_populations(symbol)
        return rows

    async def append_crowd_run(
        self, run: CrowdRunRecord, persona_days: Iterable[PersonaDayRecord]
    ) -> None:
        await self._ensure_initialized()
        items = list(persona_days)
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.append_run(run, items)

    async def fetch_crowd_runs(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[CrowdRunRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_runs(population_id, symbol, start_date, end_date)
        return rows

    async def fetch_all_crowd_runs(self, population_id: str, symbol: str) -> list[CrowdRunRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_all_runs(population_id, symbol)
        return rows

    async def fetch_persona_days(self, run_id: UUID) -> list[PersonaDayRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_persona_days(run_id)
        return rows

    async def fetch_latest_persona_states(
        self, population_id: str, symbol: str, before_date: date
    ) -> dict[str, PersonaDayRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_latest_states(population_id, symbol, before_date)
        return rows

    async def fetch_population_days(
        self, population_id: str, symbol: str
    ) -> list[PersonaDayRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_days_for_population(population_id, symbol)
        return rows

    # ── the checklist audit ───────────────────────────────

    async def upsert_crowd_run_audit(self, audit: CrowdRunAudit) -> None:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.upsert_audit(audit)

    async def fetch_crowd_run_audits(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[CrowdRunAudit]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_audits(population_id, symbol, start_date, end_date)
        return rows

    # ── model inputs (a database of their own) ────────────

    async def append_model_inputs(self, calls: Iterable[Call]) -> list[str]:
        return await model_inputs.save(settings.inputs_database_url, calls)

    # ── tool calls ────────────────────────────────────────

    async def append_persona_tool_calls(self, calls: Iterable[PersonaToolCall]) -> None:
        await self._ensure_initialized()
        items = list(calls)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.append_tool_calls(items)

    async def fetch_persona_tool_calls(self, population_id: str, symbol: str, day: date) -> list[PersonaToolCall]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_tool_calls(population_id, symbol, day)
        return rows

    # ── messages ──────────────────────────────────────────

    async def append_persona_messages(self, messages: Iterable[PersonaMessage]) -> None:
        await self._ensure_initialized()
        items = list(messages)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.append_messages(items)

    async def fetch_persona_messages(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaMessage]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_messages(population_id, symbol, start_date, end_date)
        return rows

    # ── wakes ─────────────────────────────────────────────

    async def append_persona_wakes(self, wakes: Iterable[PersonaWake]) -> None:
        await self._ensure_initialized()
        items = list(wakes)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.append_wakes(items)

    async def fetch_persona_wakes(self, population_id: str, symbol: str, day: date) -> list[PersonaWake]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_wakes(population_id, symbol, day)
        return rows

    # ── memories ──────────────────────────────────────────

    async def append_person_memories(self, memories: Iterable[PersonMemory]) -> None:
        await self._ensure_initialized()
        items = list(memories)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.append_memories(items)

    async def fetch_person_memories(self, population_id: str, symbol: str, end_date: date) -> list[PersonMemory]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_memories(population_id, symbol, end_date)
        return rows

    # ── stop views ────────────────────────────────────────

    async def append_persona_stop_views(self, views: Iterable[PersonaStopView]) -> None:
        await self._ensure_initialized()
        items = list(views)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.append_stop_views(items)

    async def fetch_persona_stop_views(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaStopView]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            return await uow.crowd_runs.fetch_stop_views(population_id, symbol, start_date, end_date)

    # ── relations ─────────────────────────────────────────

    async def append_persona_relations(self, relations: Iterable[PersonaRelation]) -> None:
        await self._ensure_initialized()
        items = list(relations)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.append_relations(items)

    async def fetch_persona_relations(self, population_id: str, symbol: str, end_date: date) -> list[PersonaRelation]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_relations(population_id, symbol, end_date)
        return rows

    # ── beliefs ───────────────────────────────────────────

    async def append_persona_beliefs(self, beliefs: Iterable[PersonaBelief]) -> None:
        await self._ensure_initialized()
        items = list(beliefs)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            await uow.crowd_runs.append_beliefs(items)

    async def fetch_latest_persona_beliefs(self, population_id: str, symbol: str) -> dict[str, list[PersonaBelief]]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_latest_beliefs(population_id, symbol)
        return rows

    async def fetch_persona_beliefs(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaBelief]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.crowd_runs is not None
            rows = await uow.crowd_runs.fetch_beliefs(population_id, symbol, start_date, end_date)
        return rows

    # ── anchors ───────────────────────────────────────────

    async def fetch_day_columns(self) -> dict[str, list[str]]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.anchors is not None
            columns = await uow.anchors.fetch_day_columns()
        return columns

    async def fetch_day_rows(self, population_id: str, symbol: str, day: date) -> dict[str, list[dict[str, Any]]]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.anchors is not None
            rows = await uow.anchors.fetch_day_rows(population_id, symbol, day)
        return rows

    async def fetch_anchors(self, population_id: str, symbol: str) -> list[Anchor]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.anchors is not None
            rows = await uow.anchors.fetch_chain(population_id, symbol)
        return rows

    async def append_anchors(self, anchors: Iterable[Anchor]) -> None:
        await self._ensure_initialized()
        items = list(anchors)
        if not items:
            return
        async with self.uow_factory() as uow:
            assert uow.anchors is not None
            await uow.anchors.append(items)

    async def set_anchor_proof(self, anchor: Anchor) -> None:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.anchors is not None
            await uow.anchors.set_proof(anchor)

    # ── anchor_starknet (SealRegistry sidecar) ────────────

    async def upsert_anchor_starknet(self, row: AnchorStarknet) -> None:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.anchor_starknet is not None
            await uow.anchor_starknet.upsert(row)

    async def fetch_anchor_starknet(
        self, population_id: str, symbol: str, network: str
    ) -> list[AnchorStarknet]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.anchor_starknet is not None
            return await uow.anchor_starknet.fetch_chain(population_id, symbol, network)
