"""The pieces every agent shares: the memory store, the evidence log, sources made once per run
and cached across runs, and tools that never raise."""
from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest

from app.config.settings import settings
from app.evidence.log import AGENT_TAIL, Datum, EvidenceLog, cited_ids, strip_citations
from app.infra.storage.base import answer_prefix, public_link, weekly_draft_prefix, weekly_issue_prefix
from app.infra.storage.memory import MemoryStore
from app.runtime.state import current_run
from app.sources.cache import source
from app.tools.base import filed

CALLS: list[int] = []


@source(ttl=timedelta(minutes=5))
async def counted(n: int) -> Datum:
    CALLS.append(n)
    await asyncio.sleep(0.01)
    return Datum("Test source", "https://example.test", {"n": n, "series": [{"i": i} for i in range(40)]})


@source()
async def broken() -> Datum:
    raise RuntimeError("the source is down")


async def test_memory_store_and_addresses():
    store = MemoryStore()
    await store.put("weekly/drafts/abc/index.html", b"<p>x</p>", "text/html")
    assert await store.exists("weekly/drafts/abc/index.html") and await store.get("weekly/drafts/abc/index.html") == b"<p>x</p>"
    assert await store.delete_prefix("weekly/drafts/abc") == 1 and not await store.exists("weekly/drafts/abc/index.html")
    assert public_link(weekly_issue_prefix(2), "https://kirkeai.org") == "https://kirkeai.org/weekly/2"
    assert public_link(weekly_draft_prefix("s3cr3t"), "https://kirkeai.org") == "https://kirkeai.org/weekly/drafts/s3cr3t"
    assert public_link(answer_prefix("p7m2x9kd", "s3cr3t"), "https://kirkeai.org") == "https://kirkeai.org/a/p7m2x9kd/s3cr3t"
    with pytest.raises(ValueError):
        public_link("runs/12")


async def test_evidence_rows_and_citations(run_state):
    row = await run_state.log.add(Datum("Test", None, {"series": list(range(30))}, kind="test.series"))
    assert run_state.log.has(row.key) and run_state.log.get(f"[{row.key}]") is row
    seen = row.for_agent()
    assert seen["evidence"] == row.key and len(seen["data"]["series"]) == AGENT_TAIL and "series_note" in seen["data"]
    assert len(row.data["series"]) == 30, "the evidence keeps the whole series"
    again = await EvidenceLog.load(run_state.run_id)
    assert again.get(row.id).kind == "test.series"
    assert cited_ids(f"up 3% [{row.key}] and [E2]") == [row.id, 2] and strip_citations("up 3% [E12].") == "up 3%."


async def test_a_source_is_made_once_per_run(run_state):
    CALLS.clear()
    first, second = await asyncio.gather(counted(1), counted(1))
    assert first is second and CALLS == [1], "two calls in one run share one fetch"
    assert first.kind == "test_contracts.counted"
    token = current_run.set(None)
    try:
        await counted(1)
    finally:
        current_run.reset(token)
    assert CALLS == [1, 1], "outside a run nothing is shared"


async def test_public_data_is_cached_across_runs(monkeypatch):
    monkeypatch.setattr(settings, "source_cache_enabled", True)
    CALLS.clear()
    token = current_run.set(None)
    try:
        await counted(7)
        cached = await counted(7)
    finally:
        current_run.reset(token)
    assert CALLS == [7] and cached.data["n"] == 7


async def test_a_tool_never_raises(ctx):
    answer = await filed(ctx, "Broken source", broken)
    assert answer["ok"] is False and "the source is down" in answer["error"]
    assert not ctx.deps.memo, "a failure is not remembered"
    good = await filed(ctx, "Test source", lambda: counted(3))
    assert good["ok"] and good["evidence"].startswith("E") and good["data"]["n"] == 3
