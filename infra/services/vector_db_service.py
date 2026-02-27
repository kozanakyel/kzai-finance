"""VectorDBService — thin service layer wrapping IVectorRepository."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
import uuid

from core.domain.vector_record import QueryVectorRecord, VectorRecord
from core.interfaces.vector_repository import IVectorRepository


class VectorDBService:
    """Service for semantic vector search operations.

    Accepts any IVectorRepository implementation via dependency injection.
    In production, pass the repository from SqlAlchemyUnitOfWork.vectors.
    In tests, pass a VectorStoreRepository(session) directly.
    """

    def __init__(self, repository: IVectorRepository) -> None:
        self._repo = repository

    async def upsert(self, items: List[VectorRecord]) -> List[uuid.UUID]:
        """Bulk upsert records; returns list of inserted/updated UUIDs."""
        return await self._repo.upsert(items)

    async def search(
        self,
        embedding: List[float],
        top_k: int = 5,
        metadata_filter: Optional[Dict[str, Any]] = None,
        metadata_exclude_filter: Optional[Dict[str, List[str]]] = None,
        metadata_include_filter: Optional[Dict[str, List[str]]] = None,
        is_include_vector: bool = False,
    ) -> List[QueryVectorRecord]:
        """Cosine similarity search with optional metadata filters."""
        return await self._repo.query(
            query_embedding=embedding,
            top_k=top_k,
            metadata_filter=metadata_filter,
            metadata_exclude_filter=metadata_exclude_filter,
            metadata_include_filter=metadata_include_filter,
            is_include_vector=is_include_vector,
        )

    async def fetch_all(
        self,
        metadata_filter: Optional[Dict[str, Any]] = None,
    ) -> List[QueryVectorRecord]:
        """Fetch all records, optionally filtered by JSONB containment."""
        return await self._repo.fetch_all(metadata_filter)

    async def delete(self, ids: List[uuid.UUID]) -> None:
        """Hard-delete records by their UUIDs."""
        return await self._repo.delete(ids)
