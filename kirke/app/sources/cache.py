"""Every source call goes through :func:`source`: made once per run, and public data once per TTL.

Inside a run (``app.runtime.state.current_run`` is set) a call with the same arguments is made once
and shared, so a chart draws exactly the numbers its desk read. Across runs, a source with a
``ttl`` is kept in ``source_cache`` for that long (decision 4 of the plan: on-chain and ETF data
daily, market data for half an hour). Failures are never cached.

    @source(ttl=timedelta(hours=6))
    async def etf_flows(days: int = 60) -> Datum: ...
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import replace
from datetime import timedelta
from functools import wraps
from typing import Any, Awaitable, Callable

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.shared.text import no_nul

from app.config.settings import settings
from app.evidence.log import Datum
from app.kzai.public import public_citation
from app.infra.db.models import SourceCache
from app.infra.db.session import session
from app.infra.tracing import trace
from app.runtime.state import current_run
from app.shared.clock import utcnow
from app.shared.logger import get_logger

logger = get_logger("sources")

HOURLY = timedelta(minutes=30)
DAILY = timedelta(hours=6)


def _key(name: str, args: tuple, kwargs: dict) -> str:
    key = f"{name}:{json.dumps([list(args), kwargs], default=str, sort_keys=True, ensure_ascii=False)}"
    if len(key) > 380:
        key = f"{key[:300]}#{hashlib.sha256(key.encode()).hexdigest()[:24]}"
    return key


async def _cache_get(key: str) -> Datum | None:
    try:
        async with session() as db:
            row = (await db.execute(select(SourceCache).where(SourceCache.key == key, SourceCache.expires_at > utcnow()))).scalar_one_or_none()
            if row is None:
                return None
            datum = Datum.from_json(row.payload)
            cited = public_citation(datum.url)
            return datum if cited == datum.url else replace(datum, url=cited)
    except Exception as exc:  # noqa: BLE001 - a cache that fails is a cache miss
        logger.warning("source cache read failed: %s", exc)
        return None


async def _cache_put(key: str, datum: Datum, ttl: timedelta) -> None:
    now = utcnow()
    try:
        async with session() as db:
            payload = no_nul(datum.as_json())     # PDFs carry \x00; Postgres JSONB refuses it
            await db.execute(insert(SourceCache).values(key=key, payload=payload, fetched_at=now, expires_at=now + ttl)
                             .on_conflict_do_update(index_elements=["key"], set_={"payload": payload, "fetched_at": now,
                                                                                    "expires_at": now + ttl}))
            await db.execute(delete(SourceCache).where(SourceCache.expires_at < now - timedelta(days=2)))
    except Exception as exc:  # noqa: BLE001
        logger.warning("source cache write failed: %s", exc)


async def _fetch(name: str, key: str, ttl: timedelta | None, fn: Callable[..., Awaitable[Datum]],
                 args: tuple, kwargs: dict) -> Datum:
    async with trace(f"source:{name}", run_type="tool", inputs={"args": list(args), **kwargs}) as span:
        if ttl and settings.source_cache_enabled:
            hit = await _cache_get(key)
            if hit is not None:
                span.set(outputs={"cached": True, "source": hit.source, "url": hit.url})
                return hit
        datum = await fn(*args, **kwargs)
        cited = public_citation(datum.url)
        if cited != datum.url:
            datum = replace(datum, url=cited)
        if not datum.kind:
            datum = replace(datum, kind=name)
        if ttl and settings.source_cache_enabled:
            await _cache_put(key, datum, ttl)
        span.set(outputs={"cached": False, "source": datum.source, "url": datum.url})
        return datum


def source(ttl: timedelta | None = None, *, kind: str | None = None) -> Callable:
    """Make an async ``-> Datum`` function a source: memoized per run, cached for ``ttl``.
    ``kind`` defaults to ``<module>.<function>``, e.g. ``flows.etf_flows``."""

    def decorate(fn: Callable[..., Awaitable[Datum]]) -> Callable[..., Awaitable[Datum]]:
        name = kind or f"{fn.__module__.rsplit('.', 1)[-1]}.{fn.__name__}"

        @wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Datum:
            key = _key(name, args, kwargs)
            run = current_run.get()
            if run is None:
                return await _fetch(name, key, ttl, fn, args, kwargs)
            pending = run.memo.get(key)
            if pending is not None:
                return await asyncio.shield(pending)
            future: asyncio.Future = asyncio.get_running_loop().create_future()
            future.add_done_callback(lambda f: f.cancelled() or f.exception())   # nobody else waiting is fine
            run.memo[key] = future
            try:
                datum = await _fetch(name, key, ttl, fn, args, kwargs)
            except BaseException as exc:
                run.memo.pop(key, None)        # a failure is not remembered: a later call may try again
                future.set_exception(exc)
                raise
            future.set_result(datum)
            return datum

        wrapper.kind = name  # type: ignore[attr-defined]
        return wrapper

    return decorate
