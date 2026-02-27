"""Abstract interface for vector store repository."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import uuid

from core.domain.vector_record import QueryVectorRecord, VectorRecord


class IVectorRepository(ABC):
    """Abstract base for pgvector-backed semantic search repositories."""

    @abstractmethod
    async def upsert(self, items: List[VectorRecord]) -> List[uuid.UUID]:
        """Bulk upsert VectorRecord items; returns inserted/updated UUIDs."""
        ...

    @abstractmethod
    async def query(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        metadata_filter: Optional[Dict[str, Any]] = None,
        metadata_exclude_filter: Optional[Dict[str, List[str]]] = None,
        metadata_include_filter: Optional[Dict[str, List[str]]] = None,
        is_include_vector: bool = False,
    ) -> List[QueryVectorRecord]:
        """Cosine similarity search with optional metadata filters."""
        ...

    @abstractmethod
    async def fetch_all(
        self,
        metadata_filter: Optional[Dict[str, Any]] = None,
    ) -> List[QueryVectorRecord]:
        """Fetch all records, optionally filtered by JSONB containment."""
        ...

    @abstractmethod
    async def delete(self, ids: List[uuid.UUID]) -> None:
        """Hard-delete records by their UUIDs."""
        ...
