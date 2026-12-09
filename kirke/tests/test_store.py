"""A run's files in the store, and a weekly draft published as an issue, in a memory bucket."""
from __future__ import annotations

import json

import pytest

from app.agents.desks.types import DeskReport, Finding
from app.documents.render import render_page
from app.documents.store import (draft_links, issue_entry, next_issue_number, publish_issue, read_index,
                                 store_draft)
from app.documents.types import KeyNumber, Publication, Section
from app.evidence.log import Datum
from app.infra.storage.base import WEEKLY_INDEX, new_code, new_secret

PDF = b"%PDF-1.7 a test document"


async def _publication(state, tier: str = "weekly_issue", title: str = "Stop-loss orders did the selling") -> Publication:
    row = await state.log.add(Datum("KZAI record", None, {"n": 1}, kind="kzai.days"))
    await state.log.add(Datum("CoinMetrics", "https://coinmetrics.io", {"mvrv": 1.188}, kind="onchain.mvrv"))
    return Publication(tier=tier, title=title, dek=f"Orders sold, people waited [{row.key}].",
                       answer=f"Mostly no [{row.key}]." if tier.startswith("short") else None,
                       key_numbers=[KeyNumber(value="94%", label="by stop-loss order", evidence=[row.key])],
                       sections=[Section(id="s1", title="The selling was orders", paragraphs=[f"Orders sold [{row.key}]."])]
                       if not tier.startswith("short") else [])


async def test_a_weekly_draft_and_its_record(run_state):
    run_state.kind = "weekly"
    run_state.fact_pool["crowd"] = DeskReport(desk="crowd", reading="Orders sold.", findings=[
        Finding(statement="Stop-loss orders sold 94%", as_of="2026-11-14", evidence=["E1"])])
    run_state.cost.add_data("Treg news search", 0.004)
    pub = await _publication(run_state)
    secret = new_secret()
    links = draft_links(run_state, secret, base="https://kirkeai.org")
    html = render_page(pub, run_state, number=1, pdf_url=links["pdf_link"])
    stored = await store_draft(run_state, pub, html, PDF, secret=secret, base="https://kirkeai.org")
    files, run = run_state.store.files, f"runs/{run_state.run_id}"
    assert stored["page"] == f"weekly/drafts/{secret}/index.html" and stored["pdf"] == f"weekly/drafts/{secret}/report.pdf"
    assert stored["link"] == f"https://kirkeai.org/weekly/drafts/{secret}" == links["link"]
    assert stored["pdf_link"] == links["pdf_link"] == f"https://kirkeai.org/weekly/drafts/{secret}/report.pdf"
    assert files[stored["page"]] == (html.encode("utf-8"), "text/html; charset=utf-8")
    assert files[stored["pdf"]] == (PDF, "application/pdf")
    assert sorted(k for k in files if k.startswith(run)) == [f"{run}/cost.json", f"{run}/evidence.json",
                                                              f"{run}/findings.json", f"{run}/publication.json"]
    evidence = json.loads(files[f"{run}/evidence.json"][0])
    assert [e["id"] for e in evidence] == [r.key for r in run_state.log.rows.values()] and evidence[1]["data"] == {"mvrv": 1.188}
    assert json.loads(files[f"{run}/findings.json"][0])["crowd"]["findings"][0]["evidence"] == ["E1"]
    assert json.loads(files[f"{run}/cost.json"][0])["total_usd"] == 0.004
    assert json.loads(files[f"{run}/publication.json"][0])["title"] == "Stop-loss orders did the selling"
    assert all(t.startswith("application/json") for k, (_, t) in files.items() if k.endswith(".json"))


async def test_an_answer_goes_to_the_askers_folder(run_state):
    code = new_code()
    report = await _publication(run_state, tier="medium_report")
    stored = await store_draft(run_state, report, "<p>report</p>", PDF, secret=(secret := new_secret()), code=code,
                               base="https://kirkeai.org")
    assert stored["page"] == f"answers/{code}/{secret}/index.html" and stored["pdf"] == f"answers/{code}/{secret}/report.pdf"
    assert stored["link"] == f"https://kirkeai.org/a/{code}/{secret}"
    short = await _publication(run_state, tier="short_answer")
    stored = await store_draft(run_state, short, "<p>short</p>", PDF, secret=(other := new_secret()), code=code)
    assert stored["pdf"] is None and stored["pdf_link"] is None, "a short answer has no PDF"
    assert not await run_state.store.exists(f"answers/{code}/{other}/report.pdf")
    with pytest.raises(ValueError):
        await store_draft(run_state, short, "<p>short</p>", secret=new_secret())


async def test_two_issues_are_published_newest_first(run_state):
    run_state.kind = "weekly"
    store = run_state.store
    assert await next_issue_number(store) == 1 and await read_index(store) == []
    drafts = {}
    for number, title in ((1, "The first week"), (2, "The second week")):
        pub = await _publication(run_state, title=title)
        secret = new_secret()
        links = draft_links(run_state, secret, base="https://kirkeai.org")
        html = render_page(pub, run_state, number=number, pdf_url=links["pdf_link"])
        drafts[number] = (await store_draft(run_state, pub, html, PDF, secret=secret, base="https://kirkeai.org"), pub)

    one = await publish_issue(store, drafts[1][0]["prefix"], 1, issue_entry(drafts[1][1], run_state), base="https://kirkeai.org")
    assert one == "https://kirkeai.org/weekly/1" and await next_issue_number(store) == 2
    with pytest.raises(ValueError):                               # the second draft was printed as issue 2
        await publish_issue(store, drafts[2][0]["prefix"], 3, issue_entry(drafts[2][1], run_state))
    two = await publish_issue(store, drafts[2][0]["prefix"], 2, issue_entry(drafts[2][1], run_state), base="https://kirkeai.org")
    assert two == "https://kirkeai.org/weekly/2"

    page = (await store.get("weekly/2/index.html")).decode("utf-8")
    assert 'href="https://kirkeai.org/weekly/2/report.pdf"' in page and "weekly/drafts/" not in page
    assert await store.get("weekly/2/report.pdf") == PDF and store.content_type("weekly/1/index.html").startswith("text/html")
    index = json.loads(await store.get(WEEKLY_INDEX))
    assert [i["number"] for i in index["issues"]] == [2, 1]
    newest = index["issues"][0]
    assert set(newest) == {"number", "title", "dek", "window_start", "window_end", "published_at", "url", "pdf_url"}
    assert newest["title"] == "The second week" and newest["dek"] == "Orders sold, people waited."
    assert newest["window_end"] == str(run_state.window_end) and newest["published_at"].endswith("Z")
    assert newest["url"] == "https://kirkeai.org/weekly/2" and newest["pdf_url"] == "https://kirkeai.org/weekly/2/report.pdf"
    assert store.content_type(WEEKLY_INDEX).startswith("application/json")

    with pytest.raises(ValueError):                               # a published number is not overwritten by accident
        await publish_issue(store, drafts[2][0]["prefix"], 2, issue_entry(drafts[2][1], run_state))
    await publish_issue(store, drafts[2][0]["prefix"], 2, {**issue_entry(drafts[2][1], run_state), "title": "Corrected"},
                        replace=True)
    assert [i["title"] for i in await read_index(store)] == ["Corrected", "The first week"]
    with pytest.raises(ValueError):
        await publish_issue(store, "runs/12", 4, issue_entry(drafts[2][1], run_state))
