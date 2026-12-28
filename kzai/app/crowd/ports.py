"""What a crowd day needs from a store. Implemented in ``app/infra/db``."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Iterable
from uuid import UUID

from app.crowd.models import CrowdRunAudit, CrowdRunRecord
from app.crowd.simulation_record import SimulationRunRecord
from app.infra.llm.recorder import Call
from app.market.ports import IMarketStore
from app.people.models import (
    Persona,
    PersonaBelief,
    PersonaDayRecord,
    PersonaStopView,
    PersonaToolCall,
    PersonMemory,
)
from app.society.models import (
    PersonaMessage,
    PersonaRelation,
    PersonaWake,
)


class ISimulationRepository(ABC):
    """Append-only run log — see `app/crowd/simulation_record.py`.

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


class IDataStore(IMarketStore):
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
    async def fetch_personas(self, population_id: str) -> list[Persona]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_personas(self, personas: Iterable[Persona]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_populations(self, symbol: str) -> list[str]:
        """Population ids with at least one persona for the symbol."""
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
    async def append_model_inputs(self, calls: Iterable[Call]) -> list[str]:
        """Keep what the model received for these decisions, in the private inputs database.
        Never raises; returns the warnings the run should carry."""
        raise NotImplementedError

    @abstractmethod
    async def append_persona_tool_calls(self, calls: Iterable[PersonaToolCall]) -> None:
        """Append-only; conflict target the UUID."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_tool_calls(
        self, population_id: str, symbol: str, day: date
    ) -> list[PersonaToolCall]:
        raise NotImplementedError

    @abstractmethod
    async def append_persona_stop_views(self, views: Iterable[PersonaStopView]) -> None:
        """Append-only: what people thought on a night their stop sold for them."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_stop_views(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaStopView]:
        raise NotImplementedError

    @abstractmethod
    async def append_persona_messages(self, messages: Iterable[PersonaMessage]) -> None:
        """Append-only."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_messages(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaMessage]:
        raise NotImplementedError

    @abstractmethod
    async def append_persona_wakes(self, wakes: Iterable[PersonaWake]) -> None:
        """Append-only: one row per person per wake-up."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_wakes(self, population_id: str, symbol: str, day: date) -> list[PersonaWake]:
        """Every wake row of one day, in slot order."""
        raise NotImplementedError

    @abstractmethod
    async def append_person_memories(self, memories: Iterable[PersonMemory]) -> None:
        """Append-only: what a person wrote of their own week or month."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_person_memories(self, population_id: str, symbol: str, end_date: date) -> list[PersonMemory]:
        """Every memory whose period ended on or before ``end_date``, oldest first."""
        raise NotImplementedError

    @abstractmethod
    async def append_persona_relations(self, relations: Iterable[PersonaRelation]) -> None:
        """Append-only: who started or stopped reading whom."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_persona_relations(self, population_id: str, symbol: str, end_date: date) -> list[PersonaRelation]:
        """Every change dated on or before ``end_date``, oldest first."""
        raise NotImplementedError

    @abstractmethod
    async def append_persona_beliefs(self, beliefs: Iterable[PersonaBelief]) -> None:
        """Append-only."""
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
    async def append_stop_views(self, views: Iterable[PersonaStopView]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_stop_views(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[PersonaStopView]:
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
