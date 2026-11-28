"""The PDF is the page printed by Chromium on A4. No second template exists.

The page's own print rules lay it out: cream to the edge of every sheet, the masthead on the
first, the running title and page number at the foot of each. There is no fixed page count; a
PDF without a page is an error.
"""
from __future__ import annotations

import io

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright
from pypdf import PdfReader

from app.shared.errors import RenderError


def page_count(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)


async def print_pdf(html: str) -> bytes:
    """Print a page to an A4 PDF with its backgrounds; as many pages as it needs, at least one."""
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                page = await browser.new_page()
                await page.emulate_media(media="print")
                # The web fonts come from Google Fonts; wait for them so the PDF prints in them.
                await page.set_content(html, wait_until="networkidle", timeout=60_000)
                await page.evaluate("() => document.fonts.ready")
                pdf = await page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
            finally:
                await browser.close()
    except PlaywrightError as exc:
        raise RenderError(f"Chromium could not print the page: {exc}") from exc
    pages = page_count(pdf)
    if pages < 1:
        raise RenderError("the PDF has no page")
    return pdf
