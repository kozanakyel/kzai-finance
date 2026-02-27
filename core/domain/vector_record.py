"""Vector record domain models for semantic search."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field


class VectorRecord(BaseModel):
    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    content: str
    embedding: List[float]
    metadata_field: Optional[Dict[str, Any]] = None


class UpsertVectorRecord(BaseModel):
    text: str
    metadata: Optional[Dict[str, Any]] = None


class QueryVectorRecord(BaseModel):
    id: uuid.UUID
    content: str
    metadata_field: Optional[Dict[str, Any]] = {}
    distance: float
    embedding: Optional[Any] = None
