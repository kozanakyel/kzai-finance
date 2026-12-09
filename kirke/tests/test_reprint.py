"""Reprint prints a stored draft page and writes only its PDF."""
from __future__ import annotations

import ast
from io import BytesIO

from pathlib import Path

import pytest
from pypdf import PdfWriter

from app.documents.reprint import PDF, draft_folder, reprint
from app.documents.store import PDF as STORE_PDF
from app.infra.storage.base import new_secret, public_link
from app.infra.storage.memory import MemoryStore
from app.shared.errors import QueueRuleError


def _pdf(title: str) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.add_metadata({"/Title": title})
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


class _Printer:
    def __init__(self, pdf: bytes) -> None:
        self.pdf = pdf
        self.calls: list[str] = []

    async def __call__(self, html: str) -> bytes:
        self.calls.append(html)
        return self.pdf


def _install(monkeypatch, pdf: bytes) -> _Printer:
    printer = _Printer(pdf)
    monkeypatch.setattr("app.documents.reprint.print_pdf", printer)
    return printer


def _draft() -> str:
    return f"weekly/drafts/{new_secret()}"


def _plant(store: MemoryStore, folder: str, html: str, pdf: bytes | None = None) -> None:
    store.files[f"{folder}/index.html"] = (html.encode(), "text/html; charset=utf-8")
    store.files[f"runs/19/publication.json"] = (b'{"tier": "weekly_issue"}', "application/json")
    if pdf is not None:
        store.files[f"{folder}/report.pdf"] = (pdf, "application/pdf")


def test_a_draft_page_names_its_folder():
    secret = new_secret()
    folder = f"weekly/drafts/{secret}"
    assert draft_folder(folder) == folder
    assert draft_folder(f"https://kirkeai.org/{folder}") == folder
    assert draft_folder(f"https://kirkeai.org/{folder}/") == folder
    assert draft_folder(f"https://kirkeai.org/{folder}/index.html") == folder
    for bad in ("runs/19", f"weekly/drafts/{secret[:-1]}", "https://kirkeai.org/weekly/3"):
        with pytest.raises(QueueRuleError, match="not a weekly draft"):
            draft_folder(bad)


def test_reprint_imports_neither_the_database_nor_a_model():
    assert PDF == STORE_PDF
    source = Path(__file__).resolve().parents[1].joinpath("app", "documents", "reprint.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
    forbidden = ("app.infra.db", "app.infra.llm", "app.infra.treg", "app.infra.http", "app.sources", "app.agents",
                 "app.tools", "app.kzai", "app.workflows", "app.documents.render", "pydantic_ai", "anthropic", "langfuse")
    for name in imported:
        assert not any(name == blocked or name.startswith(blocked + ".") for blocked in forbidden), name
    assert "render_page(" not in source


async def test_a_stored_page_is_printed_and_only_the_pdf_is_stored(monkeypatch):
    store, folder = MemoryStore(), _draft()
    html = "<!doctype html><html><body><h1>The week</h1></body></html>"
    _plant(store, folder, html)
    printer = _install(monkeypatch, _pdf("printed"))
    done = await reprint(f"https://kirkeai.org/{folder}", store=store)
    assert printer.calls == [html]
    assert done["prefix"] == folder and done["pdf"] == f"{folder}/report.pdf"
    assert done["pdf_link"] == f"{public_link(folder)}/report.pdf"
    assert done["pages"] == 1 and done["bytes"] == len(printer.pdf) and not done["replaced"]
    assert await store.get(done["pdf"]) == printer.pdf and store.content_type(done["pdf"]) == PDF
    assert store.files["runs/19/publication.json"] == (b'{"tier": "weekly_issue"}', "application/json")


async def test_an_existing_pdf_is_left_in_place(monkeypatch):
    store, folder = MemoryStore(), _draft()
    original = _pdf("already")
    _plant(store, folder, "<p>page</p>", original)
    printer = _install(monkeypatch, _pdf("again"))
    with pytest.raises(QueueRuleError, match="--force"):
        await reprint(folder, store=store)
    assert printer.calls == [] and await store.get(f"{folder}/report.pdf") == original


async def test_force_replaces_only_the_pdf(monkeypatch):
    store, folder = MemoryStore(), _draft()
    _plant(store, folder, "<p>page</p>", _pdf("old"))
    kept = {key: value for key, value in store.files.items() if not key.endswith("/report.pdf")}
    printer = _install(monkeypatch, _pdf("new"))
    done = await reprint(folder, force=bool(1), store=store)
    assert done["replaced"] and await store.get(done["pdf"]) == printer.pdf
    for key, value in kept.items():
        assert store.files[key] == value


async def test_a_missing_page_is_refused(monkeypatch):
    store, folder = MemoryStore(), _draft()
    printer = _install(monkeypatch, _pdf("none"))
    with pytest.raises(QueueRuleError, match="no stored page"):
        await reprint(folder, store=store)
    assert printer.calls == [] and not await store.exists(f"{folder}/report.pdf")


async def test_the_stored_page_prints_with_chromium():
    store, folder = MemoryStore(), _draft()
    _plant(store, folder, "<!doctype html><html><body><h1>The week</h1></body></html>")
    done = await reprint(folder, store=store)
    pdf = await store.get(done["pdf"])
    assert pdf.startswith(b"%PDF") and done["pages"] >= 1 and done["bytes"] == len(pdf)


def test_the_reprint_command_parses():
    from main import parser

    args = parser().parse_args(["reprint", "weekly/drafts/" + "a" * 24])
    assert args.page == "weekly/drafts/" + "a" * 24 and not args.force
    forced = parser().parse_args(["reprint", "https://kirkeai.org/weekly/drafts/" + "b" * 24, "--force"])
    assert forced.force and forced.page.endswith("b" * 24)


async def test_the_reprint_command_calls_reprint(monkeypatch):
    seen = {}

    async def fake(page, *, force=bool()):
        seen.update(page=page, force=force)
        return {"pdf": "weekly/drafts/x/report.pdf", "pages": 14, "bytes": 10,
                "pdf_link": "https://kirkeai.org/weekly/drafts/x/report.pdf", "replaced": bool()}

    monkeypatch.setattr("app.documents.reprint.reprint", fake)
    from main import cmd_reprint, parser

    await cmd_reprint(parser().parse_args(["reprint", "weekly/drafts/" + "c" * 24, "--force"]))
    assert seen == {"page": "weekly/drafts/" + "c" * 24, "force": bool(1)}
