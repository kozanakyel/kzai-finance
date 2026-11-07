"""Repository and datastore abstractions."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Iterable
from uuid import UUID

from core.crowd.models import CrowdRunAudit, CrowdRunRecord, Persona, PersonaDayRecord, PersonaToolCall
from core.society.models import PersonaBelief, PersonaMessage
from core.domain.entities import DailyNewspaper, DailyPrice, DailySentiment
from core.domain.simulation_record import SimulationRunRecord


class IPriceRepository(ABC):
    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_by_date(self, symbol: str, target_date: date) -> DailyPrice | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> DailyPrice | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[DailyPrice]:
        raise NotImplementedError

    @abstractmethod
    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        raise NotImplementedError


class ISentimentRepository(ABC):
    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_by_date(self, symbol: str, target_date: date) -> DailySentiment | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> DailySentiment | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[DailySentiment]:
        raise NotImplementedError

    @abstractmethod
    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        raise NotImplementedError


class INewspaperRepository(ABC):
    """Daily multi-source newspaper (plan 014) — a per-day input table.

    Keyed by ``(symbol, date)``, upserted.
    Re-creating a day's paper overwrites it — this is input data, not the
    append-only verdict log.
    """

    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyNewspaper]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(self, symbol: str, papers: Iterable[DailyNewspaper]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_by_date(self, symbol: str, target_date: date) -> DailyNewspaper | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> DailyNewspaper | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[DailyNewspaper]:
        raise NotImplementedError

    @abstractmethod
    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        raise NotImplementedError


class ISimulationRepository(ABC):
    """Append-only run log — see `core/domain/simulation_record.py`.

    Note `fetch_by_date` returns a **list**, unlike the other repositories: several
    runs of the same day is the normal case here, not an edge case.
    """

    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[SimulationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(
        self,
        records: Iterable[SimulationRunRecord],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_by_date(
        self,
        symbol: str,
        target_date: date,
    ) -> list[SimulationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> SimulationRunRecord | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[SimulationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def list_symbols(self) -> list[str]:
        """Distinct symbols that have at least one stored run.

        Lets consumers (a symbol selector) offer only what actually
        has data instead of hardcoding a symbol list.
        """
        raise NotImplementedError

    @abstractmethod
    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        raise NotImplementedError


class IDataStore(ABC):
    @abstractmethod
    async def initialize(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_prices(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_sentiments(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_sentiments(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def upsert_newspapers(
        self,
        symbol: str,
        papers: Iterable[DailyNewspaper],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_newspapers(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyNewspaper]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_simulations(
        self,
        records: Iterable[SimulationRunRecord],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_simulations(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[SimulationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all_simulations(self, symbol: str) -> list[SimulationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def list_simulation_symbols(self) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all_prices(self, symbol: str) -> list[DailyPrice]:
        """Full price history — the evaluator labels realized direction from it."""
        raise NotImplementedError

    # ── Plan 015: the ledgered crowd ────────────────────────────────────────

    @abstractmethod
    async def fetch_personas(self, population_id: str) -> list[Persona]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_personas(self, personas: Iterable[Persona]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_populations(self, symbol: str) -> list[str]:
        """Population ids with at least one persona for the symbol (plan 019 stage 2)."""
        raise NotImplementedError

    @abstractmethod
    async def append_crowd_run(
        self, run: CrowdRunRecord, persona_days: Iterable[PersonaDayRecord]
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_crowd_runs(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[CrowdRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all_crowd_runs(self, population_id: str, symbol: str) -> list[CrowdRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_days(self, run_id: UUID) -> list[PersonaDayRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest_persona_states(
        self, population_id: str, symbol: str, before_date: date
    ) -> dict[str, PersonaDayRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_population_days(
        self, population_id: str, symbol: str
    ) -> list[PersonaDayRecord]:
        raise NotImplementedError

    # ── Plan 019 stage 0: the checklist audit ───────────────────────────────

    @abstractmethod
    async def upsert_crowd_run_audit(self, audit: CrowdRunAudit) -> None:
        """Derived and deterministic, so an upsert on (run_id, rule_version)."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_crowd_run_audits(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[CrowdRunAudit]:
        raise NotImplementedError

    @abstractmethod
    async def append_persona_tool_calls(self, calls: Iterable[PersonaToolCall]) -> None:
        """Append-only (plan 019 stage 4); conflict target the UUID."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_tool_calls(
        self, population_id: str, symbol: str, day: date
    ) -> list[PersonaToolCall]:
        raise NotImplementedError

    @abstractmethod
    async def append_persona_messages(self, messages: Iterable[PersonaMessage]) -> None:
        """Append-only (plan 019 stage 5)."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_messages(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaMessage]:
        raise NotImplementedError

    @abstractmethod
    async def append_persona_beliefs(self, beliefs: Iterable[PersonaBelief]) -> None:
        """Append-only (plan 019 stage 6)."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest_persona_beliefs(self, population_id: str, symbol: str) -> dict[str, list[PersonaBelief]]:
        """Each person's beliefs from their newest reflection date; people without any are absent."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_beliefs(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaBelief]:
        raise NotImplementedError


# ── Plan 015: the ledgered crowd ────────────────────────────────────────────


class IPersonaRepository(ABC):
    """Who exists in a population — a per-population upsert table."""

    @abstractmethod
    async def fetch_population(self, population_id: str) -> list[Persona]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(self, personas: Iterable[Persona]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_populations(self, symbol: str) -> list[str]:
        raise NotImplementedError


class ICrowdRunRepository(ABC):
    """Append-only crowd run log with its per-persona rows."""

    @abstractmethod
    async def append_run(
        self, run: CrowdRunRecord, persona_days: Iterable[PersonaDayRecord]
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_runs(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[CrowdRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all_runs(self, population_id: str, symbol: str) -> list[CrowdRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_days(self, run_id: UUID) -> list[PersonaDayRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest_states(
        self, population_id: str, symbol: str, before_date: date
    ) -> dict[str, PersonaDayRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_days_for_population(
        self, population_id: str, symbol: str
    ) -> list[PersonaDayRecord]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_audit(self, audit: CrowdRunAudit) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_audits(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[CrowdRunAudit]:
        raise NotImplementedError

    @abstractmethod
    async def append_tool_calls(self, calls: Iterable[PersonaToolCall]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_tool_calls(self, population_id: str, symbol: str, day: date) -> list[PersonaToolCall]:
        raise NotImplementedError

    @abstractmethod
    async def append_messages(self, messages: Iterable[PersonaMessage]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_messages(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaMessage]:
        raise NotImplementedError

    @abstractmethod
    async def append_beliefs(self, beliefs: Iterable[PersonaBelief]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest_beliefs(self, population_id: str, symbol: str) -> dict[str, list[PersonaBelief]]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_beliefs(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaBelief]:
        raise NotImplementedError
