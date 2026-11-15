"""The first pages of an issue's PDF as pictures, for the three-page fan on kirkeai.org's home page.

Made at publish time from the printed PDF and stored next to it as ``weekly/{n}/page-1.jpg`` ...
``page-3.jpg``; the site shows them on the latest-issue card.
"""
from __future__ import annotations

import io

PAGE_WIDTH_PX = 640


def page_images(pdf: bytes, count: int = 3, width: int = PAGE_WIDTH_PX) -> list[bytes]:
    """The first ``count`` pages as JPEGs ``width`` pixels wide."""
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(pdf)
    try:
        images = []
        for index in range(min(count, len(document))):
            page = document[index]
            scale = width / page.get_width()
            image = page.render(scale=scale).to_pil().convert("RGB")
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=82, optimize=True, progressive=True)
            images.append(buffer.getvalue())
        return images
    finally:
        document.close()


async def store_page_images(store, prefix: str, pdf: bytes, count: int = 3) -> list[str]:
    """Put the page pictures under ``prefix`` (e.g. ``weekly/2``); returns their keys. Best effort: a PDF
    that cannot be read leaves no pictures and the site keeps its title card, but publishing goes on."""
    try:
        images = page_images(pdf, count)
    except Exception:  # noqa: BLE001
        return []
    keys = []
    for number, data in enumerate(images, 1):
        key = f"{prefix.rstrip('/')}/page-{number}.jpg"
        await store.put(key, data, "image/jpeg")
        keys.append(key)
    return keys
