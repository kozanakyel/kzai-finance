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


async def print_pdf(html: str) -> bytes:
    """Print the report page to an A4 PDF of exactly three pages."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page()
            await page.emulate_media(media="print")
            await page.set_content(html, wait_until="networkidle")
            await page.evaluate("() => document.fonts.ready")
            overflow = [s for s in await page.evaluate(_MEASURE) if s["over"] > 1]
            if overflow:
                raise RenderError("content does not fit its page: " + ", ".join(
                    f"{s['id']} is {s['over']}px too tall" for s in overflow))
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
