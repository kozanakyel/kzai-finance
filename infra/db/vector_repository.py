"""Vector store repository for pgvector-backed semantic search."""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.vector_record import QueryVectorRecord, VectorRecord
from core.interfaces.vector_repository import IVectorRepository
from infra.db.models import VectorORM


class VectorStoreRepository(IVectorRepository):
    """Repository for the vector_databases table.

    Supports upsert, cosine similarity search with metadata filters,
    fetch_all, and delete operations.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # Upsert
    # ------------------------------------------------------------------

    async def upsert(self, items: List[VectorRecord]) -> List[uuid.UUID]:
        """Bulk upsert VectorRecord items; conflict on id updates all fields.

        Returns the list of UUIDs that were inserted/updated.
        Uses the Table object directly to avoid the 'metadata' attribute name
        clash with SQLAlchemy's ORM MetaData.
        """
        if not items:
            return []

        table = VectorORM.__table__

        values = [
            {
                "id": item.id,
                "content": item.content,
                "embedding": item.embedding,
                "metadata": item.metadata_field,  # DB column name
            }
            for item in items
        ]

        ins = pg_insert(table).values(values)
        stmt = ins.on_conflict_do_update(
            index_elements=["id"],
            set_={
                "content": ins.excluded.content,
                "embedding": ins.excluded.embedding,
                "metadata": ins.excluded.metadata,
            },
        ).returning(table.c.id)

        try:
            result = await self._session.execute(stmt)
            await self._session.flush()
            return [row[0] for row in result.fetchall()]
        except SQLAlchemyError:
            raise

    # ------------------------------------------------------------------
    # Query (vector similarity search)
    # ------------------------------------------------------------------

    async def query(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        metadata_filter: Optional[Dict[str, Any]] = None,
        metadata_exclude_filter: Optional[Dict[str, List[str]]] = None,
        metadata_include_filter: Optional[Dict[str, List[str]]] = None,
        is_include_vector: bool = False,
    ) -> List[QueryVectorRecord]:
        """Raw SQL vector similarity search with inclusion, exclusion, and metadata filters.

        Uses the <#> operator (negative inner product) for HNSW-accelerated ordering
        and <=> (cosine distance) for the actual similarity score.

        :param query_embedding: Query vector as a list of floats.
        :param top_k: Maximum number of results to return.
        :param metadata_filter: JSONB containment filter e.g. {"tag": "finance"}.
        :param metadata_exclude_filter: Exclude rows whose metadata field matches any value.
            e.g. {"source": ["abc", "xyz"]}
        :param metadata_include_filter: Include only rows whose metadata field matches a value.
            e.g. {"source": ["abc"]}
        :param is_include_vector: Whether to include the raw embedding in results.
        :return: List of QueryVectorRecord ordered by similarity (closest first).
        """
        if top_k > 40:
            ef_search_value = max(top_k * 2, 100)
            await self._session.execute(
                text(f"SET hnsw.ef_search = {ef_search_value};")
            )

        def _vec_str(floats: List[float]) -> str:
            return "[" + ",".join(str(f) for f in floats) + "]"

        def _parse_vec(raw: Any) -> Optional[List[float]]:
            if raw is None:
                return None
            if isinstance(raw, list):
                return raw
            cleaned = str(raw).strip("[]")
            return [float(x) for x in cleaned.split(",")]

        select_cols = (
            "id, content, metadata AS metadata_field,"
            " (embedding <=> :embedding) AS similarity"
        )
        if is_include_vector:
            select_cols += ", embedding"

        where_clauses: List[str] = []
        params: Dict[str, Any] = {
            "embedding": _vec_str(query_embedding),
            "limit_val": top_k,
        }

        if metadata_filter:
            where_clauses.append("metadata @> :metadata_json")
            params["metadata_json"] = json.dumps(metadata_filter)

        if metadata_exclude_filter:
            for idx, (field, values) in enumerate(metadata_exclude_filter.items()):
                if values:
                    param_name = f"excluded_{idx}"
                    where_clauses.append(
                        f"(metadata->>'{field}' IS NULL OR"
                        f" NOT (metadata->>'{field}' = ANY(:{param_name})))"
                    )
                    params[param_name] = values

        if metadata_include_filter:
            for idx, (field, values) in enumerate(metadata_include_filter.items()):
                if values:
                    param_name = f"included_{idx}"
                    where_clauses.append(
                        f"metadata->>'{field}' = ANY(:{param_name})"
                    )
                    params[param_name] = values

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        sql = f"""
            SELECT {select_cols}
            FROM vector_databases
            {where_sql}
            ORDER BY embedding <#> :embedding ASC
            LIMIT :limit_val
        """

        try:
            result = await self._session.execute(text(sql), params)
            rows = result.fetchall()

            matches: List[QueryVectorRecord] = []
            for row in rows:
                rd = dict(row._mapping)
                rec = QueryVectorRecord(
                    id=rd["id"],
                    content=rd["content"],
                    metadata_field=rd["metadata_field"],
                    distance=float(rd["similarity"]),  # cosine distance: 0 = identical
                )
                if is_include_vector:
                    rec.embedding = _parse_vec(rd.get("embedding"))
                matches.append(rec)
            return matches
        except SQLAlchemyError:
            raise

    # ------------------------------------------------------------------
    # Fetch all
    # ------------------------------------------------------------------

    async def fetch_all(
        self,
        metadata_filter: Optional[Dict[str, Any]] = None,
    ) -> List[QueryVectorRecord]:
        """Fetch records, optionally filtered by JSONB containment."""
        stmt = select(VectorORM)
        if metadata_filter:
            stmt = stmt.where(VectorORM.metadata_field.contains(metadata_filter))

        try:
            result = await self._session.execute(stmt)
            rows = result.scalars().all()
            return [
                QueryVectorRecord(
                    id=row.id,
                    content=row.content,
                    metadata_field=row.metadata_field,
                    distance=0.0,
                )
                for row in rows
            ]
        except SQLAlchemyError:
            raise

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    async def delete(self, ids: List[uuid.UUID]) -> None:
        """Hard-delete records by their UUIDs."""
        if not ids:
            return

        stmt = select(VectorORM).where(VectorORM.id.in_(ids))
        try:
            result = await self._session.execute(stmt)
            instances = result.scalars().all()
            for instance in instances:
                await self._session.delete(instance)
            await self._session.flush()
        except SQLAlchemyError:
            raise
