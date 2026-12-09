"""A run keeps its text when storing the draft fails.

The piece is written on the row before any file is uploaded. A PDF the store will not take, or an
index that cannot be read, leaves the run failed with its output and draft address filled in.
No model is called: the lead is a stand-in.
"""
from __future__ import annotations

import asyncio

from app.documents.types import Publication, Section
from app.infra.db.models import Run
from app.infra.db.session import session
from app.infra.storage.base import WEEKLY_INDEX
from app.infra.storage.memory import MemoryStore
from app.workflows.agentic.common import execute
from app.shared.errors import ExternalAPIError

PDF = b"%PDF-1.7 a test document"
TITLE = "Stop-loss orders did the selling"


def _publication() -> Publication:
    return Publication(tier="weekly_issue", title=TITLE, dek="Orders sold, people waited.",
                       sections=[Section(id="s1", title="The selling was orders", paragraphs=["Orders sold."])])


def _stand_in(monkeypatch) -> None:
    async def lead(state, task):
        state.tier = "weekly_issue"
        return {}, _publication()

    async def printed(html: str) -> bytes:
        return PDF

    monkeypatch.setattr("app.workflows.agentic.common.run_lead", lead)
    monkeypatch.setattr("app.documents.pdf.print_pdf", printed)


async def _saved(run_id: int) -> dict:
    async with session() as db:
        row = await db.get(Run, run_id)
        output = row.output or {}
        links = output.get("links") or {}
        return {"status": row.status, "draft_key": row.draft_key, "title": row.title, "error": row.error,
                "publication": (output.get("publication") or {}).get("title"), "number": output.get("number"),
                "pdf_link": links.get("pdf_link"), "finished": row.finished_at is not None}


class _DraftStore(MemoryStore):
    """A store whose puts yield, so a PDF failure can be told from a page that has not landed yet."""

    def __init__(self, run_id: int, *, fail_pdf: bool = bool()) -> None:
        super().__init__()
        self.run_id = run_id
        self.fail_pdf = fail_pdf
        self.entered: list[str] = []
        self.finished: list[str] = []
        self.at_first: dict | None = None
        self.at_pdf: dict | None = None

    async def put(self, key: str, data: bytes, content_type: str) -> str:
        self.entered.append(key)
        if self.at_first is None:
            self.at_first = await _saved(self.run_id)
        if key.endswith("/report.pdf"):
            # Recorded as the put starts, before this call yields, so a parallel upload would
            # not yet have finished the page.
            self.at_pdf = {"finished": list(self.finished), "row": await _saved(self.run_id)}
            if self.fail_pdf:
                raise ExternalAPIError('the report store refused report.pdf: HTTP 503 {"error":"storage_unavailable"}')
        await asyncio.sleep(0)
        stored = await super().put(key, data, content_type)
        self.finished.append(key)
        return stored


class _IndexDown(MemoryStore):
    def __init__(self) -> None:
        super().__init__()
        self.puts = 0

    async def exists(self, key: str) -> bool:
        if key == WEEKLY_INDEX:
            raise ExternalAPIError("the report store did not answer: ConnectError")
        return await super().exists(key)

    async def put(self, key: str, data: bytes, content_type: str) -> str:
        self.puts += 1
        return await super().put(key, data, content_type)


async def test_the_text_is_saved_before_the_pdf_and_kept_when_the_pdf_fails(run_state, monkeypatch):
    _stand_in(monkeypatch)
    run_state.kind = "weekly"
    store = _DraftStore(run_state.run_id, fail_pdf=True)
    run_state.store = store
    outcome = await execute(run_state, "Draft the weekly issue.")
    saved = await _saved(run_state.run_id)

    assert outcome["status"] == "failed" and "503" in outcome["error"]
    assert saved["status"] == "failed" and saved["finished"] and "storage_unavailable" in saved["error"]
    assert saved["publication"] == TITLE and saved["title"] == TITLE
    assert saved["draft_key"] and saved["draft_key"].startswith("weekly/drafts/")
    assert saved["number"] == 1 and saved["pdf_link"].startswith("https://kirkeai.org/weekly/drafts/")
    assert store.at_first["status"] == "running" and store.at_first["publication"] == TITLE
    assert store.at_first["draft_key"] == saved["draft_key"] and store.at_first["number"] == 1
    assert store.at_pdf["row"]["status"] == "running"
    assert any(key.endswith("/index.html") for key in store.at_pdf["finished"])
    assert not any(key.endswith("/report.pdf") for key in store.finished)
    assert await store.exists(f"{saved['draft_key']}/index.html")
    assert not await store.exists(f"{saved['draft_key']}/report.pdf")


async def test_a_stored_weekly_is_still_a_draft(run_state, monkeypatch):
    _stand_in(monkeypatch)
    run_state.kind = "weekly"
    store = _DraftStore(run_state.run_id)
    run_state.store = store
    outcome = await execute(run_state, "Draft the weekly issue.")
    saved = await _saved(run_state.run_id)
    assert outcome["status"] == "draft" and saved["status"] == "draft" and saved["error"] is None
    assert saved["publication"] == TITLE and saved["draft_key"].startswith("weekly/drafts/")
    assert saved["number"] == 1 and await store.get(f"{saved['draft_key']}/report.pdf") == PDF
    assert store.at_pdf["row"]["status"] == "running" and store.at_pdf["row"]["publication"] == TITLE


async def test_an_unreadable_index_still_leaves_the_text(run_state, monkeypatch):
    _stand_in(monkeypatch)
    run_state.kind = "weekly"
    store = _IndexDown()
    run_state.store = store
    outcome = await execute(run_state, "Draft the weekly issue.")
    saved = await _saved(run_state.run_id)
    assert outcome["status"] == "failed" and "ConnectError" in outcome["error"]
    assert saved["status"] == "failed" and saved["publication"] == TITLE
    assert saved["draft_key"].startswith("weekly/drafts/") and saved["number"] is None
    assert store.puts == 0


async def test_a_run_that_fails_before_a_piece_keeps_an_empty_output(run_state, monkeypatch):
    async def lead(state, task):
        raise RuntimeError("the lead did not answer")

    monkeypatch.setattr("app.workflows.agentic.common.run_lead", lead)
    outcome = await execute(run_state, "Answer the question.", code="abcd2345")
    saved = await _saved(run_state.run_id)
    assert outcome["status"] == "failed" and "RuntimeError" in outcome["error"]
    assert saved["status"] == "failed" and saved["publication"] is None and saved["draft_key"] is None
