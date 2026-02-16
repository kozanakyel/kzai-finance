"""OpenAI vector store service for file search workflows."""

from __future__ import annotations

import asyncio
import os
import time
from typing import Any

from openai import AsyncOpenAI, NOT_GIVEN

from core.config.settings import settings


class OpenAIVectorStoreService:
    def __init__(self, client: AsyncOpenAI | None = None):
        self.client = client or AsyncOpenAI(api_key=settings.openai_api_key)

    async def create_vector_store(
        self,
        name: str | None = None,
        description: str | None = None,
        file_ids: list[str] | None = None,
        metadata: dict[str, str] | None = None,
        expires_days: int | None = None,
    ) -> Any:
        expires_after = (
            {"anchor": "last_active_at", "days": expires_days}
            if expires_days is not None
            else NOT_GIVEN
        )
        return await self.client.vector_stores.create(
            name=name if name is not None else NOT_GIVEN,
            description=description if description is not None else NOT_GIVEN,
            file_ids=file_ids if file_ids else NOT_GIVEN,
            metadata=metadata if metadata is not None else NOT_GIVEN,
            expires_after=expires_after,
        )

    async def retrieve_vector_store(self, vector_store_id: str) -> Any:
        return await self.client.vector_stores.retrieve(vector_store_id)

    async def update_vector_store(
        self,
        vector_store_id: str,
        name: str | None = None,
        metadata: dict[str, str] | None = None,
        expires_days: int | None = None,
    ) -> Any:
        expires_after = (
            {"anchor": "last_active_at", "days": expires_days}
            if expires_days is not None
            else NOT_GIVEN
        )
        return await self.client.vector_stores.update(
            vector_store_id=vector_store_id,
            name=name if name is not None else NOT_GIVEN,
            metadata=metadata if metadata is not None else NOT_GIVEN,
            expires_after=expires_after,
        )

    async def delete_vector_store(self, vector_store_id: str) -> Any:
        return await self.client.vector_stores.delete(vector_store_id)

    async def list_vector_stores(self, limit: int = 20, order: str = "desc") -> list[Any]:
        paginator = self.client.vector_stores.list(limit=limit, order=order)
        result: list[Any] = []
        async for item in paginator:
            result.append(item)
            if len(result) >= limit:
                break
        return result

    async def search_vector_store(
        self,
        vector_store_id: str,
        query: str | list[str],
        max_num_results: int | None = None,
        rewrite_query: bool | None = None,
    ) -> list[Any]:
        paginator = self.client.vector_stores.search(
            vector_store_id=vector_store_id,
            query=query,
            max_num_results=max_num_results if max_num_results is not None else NOT_GIVEN,
            rewrite_query=rewrite_query if rewrite_query is not None else NOT_GIVEN,
        )
        results: list[Any] = []
        async for item in paginator:
            results.append(item)
        return results

    async def upload_file(self, file_path: str, purpose: str = "assistants") -> Any:
        with open(file_path, "rb") as input_file:
            return await self.client.files.create(file=input_file, purpose=purpose)

    async def delete_file(self, file_id: str) -> Any:
        return await self.client.files.delete(file_id)

    async def attach_file_to_vector_store(
        self,
        vector_store_id: str,
        file_id: str,
        attributes: dict[str, str | float | bool] | None = None,
        chunking_strategy: dict[str, Any] | None = None,
    ) -> Any:
        return await self.client.vector_stores.files.create(
            vector_store_id=vector_store_id,
            file_id=file_id,
            attributes=attributes if attributes is not None else NOT_GIVEN,
            chunking_strategy=(
                chunking_strategy if chunking_strategy is not None else NOT_GIVEN
            ),
        )

    async def retrieve_vector_store_file(self, vector_store_id: str, file_id: str) -> Any:
        return await self.client.vector_stores.files.retrieve(
            vector_store_id=vector_store_id,
            file_id=file_id,
        )

    async def delete_vector_store_file(self, vector_store_id: str, file_id: str) -> Any:
        return await self.client.vector_stores.files.delete(
            vector_store_id=vector_store_id,
            file_id=file_id,
        )

    async def wait_until_vector_store_ready(
        self,
        vector_store_id: str,
        timeout_seconds: float = 180.0,
        poll_interval_seconds: float = 2.0,
    ) -> Any:
        deadline = time.monotonic() + timeout_seconds
        while True:
            vector_store = await self.retrieve_vector_store(vector_store_id)
            status = getattr(vector_store, "status", None)
            if status == "completed":
                return vector_store
            if status == "expired":
                raise RuntimeError(f"Vector store expired before readiness: {vector_store_id}")
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for vector store readiness: {vector_store_id}")
            await asyncio.sleep(poll_interval_seconds)

    async def wait_until_vector_store_file_ready(
        self,
        vector_store_id: str,
        file_id: str,
        timeout_seconds: float = 180.0,
        poll_interval_seconds: float = 2.0,
    ) -> Any:
        deadline = time.monotonic() + timeout_seconds
        while True:
            vector_store_file = await self.retrieve_vector_store_file(
                vector_store_id=vector_store_id,
                file_id=file_id,
            )
            status = getattr(vector_store_file, "status", None)
            if status == "completed":
                return vector_store_file
            if status == "failed":
                last_error = getattr(vector_store_file, "last_error", None)
                raise RuntimeError(
                    f"Vector store file indexing failed for {file_id}: {last_error}"
                )
            if status == "cancelled":
                raise RuntimeError(f"Vector store file indexing cancelled for {file_id}")
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for vector store file indexing: {file_id}")
            await asyncio.sleep(poll_interval_seconds)

    async def upload_and_attach_file(
        self,
        vector_store_id: str,
        file_path: str,
        purpose: str = "assistants",
        attributes: dict[str, str | float | bool] | None = None,
        chunking_strategy: dict[str, Any] | None = None,
    ) -> tuple[Any, Any]:
        if not os.path.exists(file_path):
            raise FileNotFoundError(file_path)
        uploaded_file = await self.upload_file(file_path=file_path, purpose=purpose)
        vector_store_file = await self.attach_file_to_vector_store(
            vector_store_id=vector_store_id,
            file_id=uploaded_file.id,
            attributes=attributes,
            chunking_strategy=chunking_strategy,
        )
        return uploaded_file, vector_store_file
