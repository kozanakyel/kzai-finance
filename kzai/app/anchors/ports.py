"""What the anchor step needs from a store. Implemented in ``app/infra/db``."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import date
from typing import Any

from app.anchors.models import Anchor, AnchorStarknet
from app.crowd.models import CrowdRunRecord


class IAnchorStore(ABC):
    @abstractmethod
    async def fetch_crowd_runs(
        self, population_id: str, symbol: str, start_date: date, end_date: date
    ) -> list[CrowdRunRecord]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_day_columns(self) -> dict[str, list[str]]:
        """The columns that the tables of a crowd day have in the database now."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_day_rows(self, population_id: str, symbol: str, day: date) -> dict[str, list[dict[str, Any]]]:
        """Every row stored for one crowd day, per table, as the tables hold them."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_anchors(self, population_id: str, symbol: str) -> list[Anchor]:
        """The chain of one crowd, oldest first."""
        raise NotImplementedError

    @abstractmethod
    async def append_anchors(self, anchors: Iterable[Anchor]) -> None:
        """Insert new rows; a row that already exists is left exactly as it is."""
        raise NotImplementedError

    @abstractmethod
    async def set_anchor_proof(self, anchor: Anchor) -> None:
        """Store the row's proof fields (``ots_*``, ``bitcoin_height``); nothing else is written."""
        raise NotImplementedError


class IAnchorStarknetStore(ABC):
    """Persistence for SealRegistry publish attempts. Separate from append-only ``anchors``."""

    @abstractmethod
    async def upsert_anchor_starknet(self, row: AnchorStarknet) -> None:
        """Insert or update the row keyed by (symbol, population_id, day, network)."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_anchor_starknet(
        self, population_id: str, symbol: str, network: str
    ) -> list[AnchorStarknet]:
        """Published rows for one crowd on one network, oldest day first."""
        raise NotImplementedError
