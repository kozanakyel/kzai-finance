"""The PDF is the page printed by WeasyPrint on A4. No second template exists.

The page's own print rules lay it out: cream to the edge of every sheet, the masthead on the
first, the running title and page number at the foot of each. There is no fixed page count; a
PDF without a page is an error. WeasyPrint is a library, not a browser: the page has no script,
its charts are inline SVG, and its web fonts come from Google Fonts.
"""
from __future__ import annotations

import asyncio
import io
import logging

from pypdf import PdfReader
from weasyprint import HTML
from weasyprint.urls import URLFetcher

from app.shared.errors import RenderError

# Google Fonts gives a client it does not know as a browser one static file per width of Mona Sans,
# and WeasyPrint would set the text in the narrowest. Asking without the width axis gives the
# normal width only, as a browser shows it.
_MONA_ANY_WIDTH = "Mona+Sans:wdth,wght@75..125,400..600"
_MONA_NORMAL_WIDTH = "Mona+Sans:wght@400..600"

# WeasyPrint warns for every CSS rule it does not know (screen-only ones such as text-wrap); those
# are not faults of the page.
logging.getLogger("weasyprint").setLevel(logging.ERROR)


class _Fetcher(URLFetcher):
    def fetch(self, url, headers=None):
        if url.startswith("https://fonts.googleapis.com/css2?"):
            url = url.replace(_MONA_ANY_WIDTH, _MONA_NORMAL_WIDTH)
        return super().fetch(url, headers)


def page_count(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)


def _print(html: str) -> bytes:
    return HTML(string=html, media_type="print", url_fetcher=_Fetcher(timeout=30)).write_pdf()


async def print_pdf(html: str) -> bytes:
    """Print a page to an A4 PDF with its backgrounds; as many pages as it needs, at least one."""
    try:
        pdf = await asyncio.to_thread(_print, html)
    except Exception as exc:  # noqa: BLE001 - any failure inside the printer is a failed print
        raise RenderError(f"WeasyPrint could not print the page: {exc}") from exc
    pages = page_count(pdf)
    if pages < 1:
        raise RenderError("the PDF has no page")
    return pdf
