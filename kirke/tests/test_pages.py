"""The three-page fan's pictures: a real printed page becomes JPEGs in the store."""
from __future__ import annotations

from app.documents.pages import store_page_images
from app.documents.pdf import print_pdf
from app.infra.storage.memory import MemoryStore

HTML = ("<html><body>" + "".join(f'<section style="break-after: page"><h1>Page {i}</h1></section>' for i in range(1, 5))
        + "</body></html>")


async def test_the_first_three_pages_become_pictures():
    store = MemoryStore()
    keys = await store_page_images(store, "weekly/9", await print_pdf(HTML))
    assert keys == ["weekly/9/page-1.jpg", "weekly/9/page-2.jpg", "weekly/9/page-3.jpg"]
    assert (await store.get(keys[0]))[:2] == b"\xff\xd8" and store.content_type(keys[0]) == "image/jpeg"
    assert await store_page_images(store, "weekly/9", b"not a pdf") == []
