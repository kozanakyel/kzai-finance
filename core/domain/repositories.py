"""Repository and datastore abstractions."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Iterable

from core.domain.calibration_record import CalibrationRunRecord
from core.domain.entities import DailyNewspaper, DailyPrice, DailySentiment, NewsItem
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


class INewsRepository(ABC):
    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[NewsItem]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(self, symbol: str, news_items: Iterable[NewsItem]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_by_date(self, symbol: str, target_date: date) -> NewsItem | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> NewsItem | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[NewsItem]:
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

    Same shape as ``INewsRepository``: keyed by ``(symbol, date)``, upserted.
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

        Lets consumers (the Streamlit symbol selector) offer only what actually
        has data instead of hardcoding a symbol list.
        """
        raise NotImplementedError

    @abstractmethod
    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        raise NotImplementedError


class ICalibrationRepository(ABC):
    """Append-only calibration log — see `core/domain/calibration_record.py`.

    Mirrors `ISimulationRepository`: `fetch_by_date` returns a **list** because
    several calibration runs on the same day is the normal case, not an edge case.
    """

    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[CalibrationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(
        self,
        records: Iterable[CalibrationRunRecord],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_by_date(
        self,
        symbol: str,
        target_date: date,
    ) -> list[CalibrationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> CalibrationRunRecord | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest_met(self, symbol: str) -> CalibrationRunRecord | None:
        """Newest run whose walk-forward verdict is "MET" — the θ daily flows adopt.

        None when the symbol has no MET calibration yet: callers fall back to the
        default θ and must record that they did.
        """
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[CalibrationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def list_symbols(self) -> list[str]:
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
    async def fetch_news(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[NewsItem]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_news(self, symbol: str, items: Iterable[NewsItem]) -> None:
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

    @abstractmethod
    async def upsert_calibrations(
        self,
        records: Iterable[CalibrationRunRecord],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_calibrations(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[CalibrationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all_calibrations(self, symbol: str) -> list[CalibrationRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest_met_calibration(
        self,
        symbol: str,
    ) -> CalibrationRunRecord | None:
        raise NotImplementedError

    @abstractmethod
    async def list_calibration_symbols(self) -> list[str]:
        raise NotImplementedError
