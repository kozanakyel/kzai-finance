"""The PDF is the report page printed by Chromium on A4. No second template exists.

Before printing, every sheet is measured: content taller than its page is an error, never a
silent cut. After printing, the page count must be three.
"""
from __future__ import annotations

import io

from playwright.async_api import async_playwright
from pypdf import PdfReader

from desk.shared.errors import RenderError

_MEASURE = """() => [...document.querySelectorAll('.sheet')].map(sheet => {
    const body = sheet.querySelector('.body');
    return {id: sheet.id, over: Math.round(body.scrollHeight - body.clientHeight), fonts: document.fonts.size};
})"""


async def _open(browser, html: str):
    page = await browser.new_page()
    await page.emulate_media(media="print")
    await page.set_content(html, wait_until="networkidle")
    await page.evaluate("() => document.fonts.ready")
    return page


async def overflow(html: str) -> dict[str, int]:
    """How many CSS pixels each sheet's content is taller than its A4 page, by sheet id
    (p1, p2, p3). Empty when everything fits. One line of body text is about 26 px."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            page = await _open(browser, html)
            return {s["id"]: s["over"] for s in await page.evaluate(_MEASURE) if s["over"] > 1}
        finally:
            await browser.close()


async def print_pdf(html: str) -> bytes:
    """Print the report page to an A4 PDF of exactly three pages."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            page = await _open(browser, html)
            too_tall = {s["id"]: s["over"] for s in await page.evaluate(_MEASURE) if s["over"] > 1}
            if too_tall:
                raise RenderError("content does not fit its page: " + ", ".join(
                    f"{sheet} is {over}px too tall" for sheet, over in too_tall.items()))
            pdf = await page.pdf(format="A4", print_background=True, prefer_css_page_size=True,
                                 margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        finally:
            await browser.close()
    pages = len(PdfReader(io.BytesIO(pdf)).pages)
    if pages != 3:
        raise RenderError(f"the PDF has {pages} pages, the template is three")
    return pdf


def page_count(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)
