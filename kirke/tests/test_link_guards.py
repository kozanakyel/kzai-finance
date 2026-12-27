"""Render-time and publish-time guards refuse internal KZAI addresses in a draft or an issue."""
from __future__ import annotations

import pytest

from app.documents.citations import published_text_problems, reader_link, refuse_unpublished
from app.documents.render import find_problems, render_page
from app.documents.store import issue_entry, publish_issue, store_draft
from app.documents.types import KeyNumber, Publication, Section
from app.evidence.log import Datum
from app.infra.storage.base import new_secret
from app.infra.storage.memory import MemoryStore

PDF = b"%PDF-1.7 a test document"
INTERNAL = "http://kzai-api:8000/crowd/record/BTCUSDT"


def _weekly(crowd_key: str) -> Publication:
    return Publication(
        tier="weekly_issue", title="Stop-loss orders did the selling",
        dek=f"The simulated crowd sold [{crowd_key}].",
        key_numbers=[KeyNumber(value="94%", label="by stop-loss order", evidence=[crowd_key])],
        sections=[Section(id="s1", title="The selling was orders",
                          paragraphs=[f"Orders sold [{crowd_key}]."])],
    )


async def test_render_drops_an_internal_source_link_and_find_problems_names_it(run_state):
    row = await run_state.log.add(Datum("KZAI record", INTERNAL, {"n": 1}, kind="kzai.record"))
    pub = _weekly(row.key)
    html = render_page(pub, run_state, number=8)
    assert INTERNAL not in html
    assert "kzai-api" not in html
    assert reader_link(INTERNAL) is None
    problems = find_problems(pub, run_state)
    assert any("non-public" in p or "internal" in p or "kzai-api" in p for p in problems), problems


async def test_render_keeps_a_public_kzai_citation(run_state):
    row = await run_state.log.add(Datum("KZAI record", "https://kzai.org/record", {"n": 1}, kind="kzai.record"))
    pub = _weekly(row.key)
    html = render_page(pub, run_state, number=8)
    assert 'href="https://kzai.org/record"' in html
    assert find_problems(pub, run_state) == []
    assert published_text_problems(html) == []


@pytest.mark.parametrize("leak", [
    "http://kzai-api:8000/crowd/days/BTCUSDT/2026-11-13",
    "http://localhost:8000/x",
    "http://127.0.0.1/x",
    "http://192.168.0.9/x",
    "https://api.kzai.org/crowd/record/BTCUSDT",
    "https://mcp.kzai.org/mcp",
])
def test_publish_scan_catches_each_blocked_host(leak):
    html = f'<html><a href="{leak}">{leak}</a></html>'
    problems = published_text_problems(html, where="issue 8")
    assert problems, leak
    with pytest.raises(ValueError, match="non-public"):
        refuse_unpublished(html, where="issue 8")


async def test_store_and_publish_refuse_a_draft_that_leaked_an_internal_url(run_state):
    run_state.kind = "weekly"
    row = await run_state.log.add(Datum("KZAI record", "https://kzai.org/record", {"n": 1}, kind="kzai.record"))
    pub = _weekly(row.key)
    secret = new_secret()
    leaked_html = (
        '<html><meta name="kirke:issue" content="8">'
        f'<a href="{INTERNAL}">{INTERNAL}</a></html>'
    )
    with pytest.raises(ValueError, match="non-public"):
        await store_draft(run_state, pub, leaked_html, PDF, secret=secret, base="https://kirkeai.org")

    store = MemoryStore()
    prefix = f"weekly/drafts/{secret}"
    await store.put(f"{prefix}/index.html", leaked_html.encode("utf-8"), "text/html; charset=utf-8")
    await store.put(f"{prefix}/report.pdf", PDF + INTERNAL.encode(), "application/pdf")
    with pytest.raises(ValueError, match="non-public"):
        await publish_issue(store, prefix, 8, issue_entry(pub, run_state), base="https://kirkeai.org")
    assert not await store.exists("weekly/8/index.html")


async def test_a_clean_public_draft_still_publishes(run_state):
    run_state.kind = "weekly"
    row = await run_state.log.add(Datum("KZAI record", "https://kzai.org/record", {"n": 1}, kind="kzai.record"))
    pub = _weekly(row.key)
    secret = new_secret()
    html = render_page(pub, run_state, number=1, pdf_url="https://kirkeai.org/weekly/drafts/x/report.pdf")
    stored = await store_draft(run_state, pub, html, PDF, secret=secret, base="https://kirkeai.org")
    url = await publish_issue(run_state.store, stored["prefix"], 1, issue_entry(pub, run_state),
                              base="https://kirkeai.org")
    assert url == "https://kirkeai.org/weekly/1"
    page = (await run_state.store.get("weekly/1/index.html")).decode("utf-8")
    assert "kzai-api" not in page and "https://kzai.org/record" in page
