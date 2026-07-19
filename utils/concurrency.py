"""Bounded concurrency helpers for batched async work (LLM fan-out)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import TypeVar

T = TypeVar("T")


async def gather_bounded(
    factories: Iterable[Callable[[], Awaitable[T]]],
    limit: int,
) -> list[T]:
    """Run awaitables produced by ``factories`` with at most ``limit`` in flight.

    Takes zero-arg factories (not coroutines) so nothing is scheduled before a
    semaphore slot is free. Results keep input order, like ``asyncio.gather``.
    """
    factories = list(factories)
    if not factories:
        return []
    if limit < 1:
        limit = 1

    semaphore = asyncio.Semaphore(limit)

    async def _run(factory: Callable[[], Awaitable[T]]) -> T:
        async with semaphore:
            return await factory()

    return list(await asyncio.gather(*[_run(f) for f in factories]))
