"""Whether a source address may appear as a link a reader can open.

The page already refuses to link an ``api.`` host, because those want a key. This
module is the leak guard: internal Docker names, loopback, private IPs, the
key-gated KZAI API and the MCP endpoint must never ship in published HTML or PDF.
"""
from __future__ import annotations

import io
from urllib.parse import urlsplit

from pypdf import PdfReader

from app.kzai.public import citation_block_reason, leaked_addresses


def reader_link(url: str | None) -> str | None:
    """A source address a reader can open: public http(s) only, never an API or internal host."""
    if not url or citation_block_reason(url):
        return None
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc or parts.netloc.lower().startswith("api."):
        return None
    return url


def cited_url_problems(url: str | None, *, where: str) -> list[str]:
    reason = citation_block_reason(url)
    return [f"{where} cites {reason}"] if reason else []


def published_text_problems(html: str, pdf: bytes | None = None, *, where: str = "the draft") -> list[str]:
    """Non-public addresses still present in the page or the PDF that would ship."""
    problems: list[str] = []
    leaks = leaked_addresses(html)
    if leaks:
        problems.append(f"{where} HTML still carries a non-public address: {', '.join(leaks)}")
    if pdf:
        text = _pdf_text(pdf)
        leaks = leaked_addresses(text)
        if leaks:
            problems.append(f"{where} PDF still carries a non-public address: {', '.join(leaks)}")
    return problems


def refuse_unpublished(html: str, pdf: bytes | None = None, *, where: str = "the draft") -> None:
    problems = published_text_problems(html, pdf, where=where)
    if problems:
        raise ValueError("; ".join(problems))


def _pdf_text(pdf: bytes) -> str:
    raw = pdf.decode("latin-1", errors="ignore")
    try:
        reader = PdfReader(io.BytesIO(pdf))
        extracted = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception:  # noqa: BLE001 - a stub PDF in tests still gets a byte scan
        extracted = ""
    return f"{raw}\n{extracted}"
