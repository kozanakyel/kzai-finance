"""Perplexity Search (``POST https://api.perplexity.ai/search``) with our own key, date-filtered.

Used wherever the paper or a person searches Perplexity (owner, 2026-11-09). Through Treg the
same search bills the same Perplexity credit, but Treg's catalog row declares no date filter
(it answers 400 ``catalog_parameter_invalid`` for ``search_recency_filter`` and the
``search_*_date_filter`` fields), so it returned pages from weeks or years back. Here the
publication-date filter is sent; the window is widened by a day on each side because the
filter's bounds are not documented as inclusive. Price: $5 per 1,000 successful requests
(docs.perplexity.ai pricing, read 2026-11-09).

The answer comes back in Treg's shape (``TregSearch`` of ``TregItem``) so the newspaper and the
person's search ladder read it like any other provider.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from app.config.settings import settings
from app.infra.services.treg_service import TregCall, TregSearch, normalize_perplexity

SEARCH_URL = "https://api.perplexity.ai/search"
SEARCH_COST_MICRO = 5_000           # $0.005 a successful request
ENDPOINT_ID = "perplexity.search"


def search_body(query: str, start: Optional[date], end: Optional[date], max_results: int = 10) -> dict[str, Any]:
    body: dict[str, Any] = {"query": query, "max_results": max_results}
    if start is not None:
        body["search_after_date_filter"] = (start - timedelta(days=1)).strftime("%m/%d/%Y")
    if end is not None:
        body["search_before_date_filter"] = (end + timedelta(days=1)).strftime("%m/%d/%Y")
    return body


async def perplexity_search(
    query: str, start: Optional[date] = None, end: Optional[date] = None, max_results: int = 10,
    transport: httpx.AsyncBaseTransport | None = None, timeout_s: float = 60.0,
) -> TregSearch:
    """Ranked pages published from ``start`` to ``end``. Never raises: a failure is a
    ``TregSearch`` whose call is not ok."""
    body = search_body(query, start, end, max_results)
    headers = {"Authorization": f"Bearer {settings.perplexity_api_key}"}
    try:
        async with httpx.AsyncClient(timeout=timeout_s, transport=transport) as client:
            response = await client.post(SEARCH_URL, json=body, headers=headers)
            if response.status_code == 429:
                await asyncio.sleep(2.0)
                response = await client.post(SEARCH_URL, json=body, headers=headers)
    except Exception as exc:  # noqa: BLE001
        return TregSearch(call=TregCall(endpoint_id=ENDPOINT_ID, status_code=0, error=f"{type(exc).__name__}: {exc}"))
    if response.status_code != 200:
        return TregSearch(call=TregCall(endpoint_id=ENDPOINT_ID, status_code=response.status_code,
                                        error=response.text[:300]))
    data = response.json()
    call = TregCall(endpoint_id=ENDPOINT_ID, status_code=200, data=data, cost_micro=SEARCH_COST_MICRO,
                    served_by="perplexity")
    return TregSearch(call=call, items=normalize_perplexity(data, datetime.now(timezone.utc)))


__all__ = ["ENDPOINT_ID", "SEARCH_COST_MICRO", "SEARCH_URL", "perplexity_search", "search_body"]
