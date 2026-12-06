"""Print a stored draft page to PDF, and store only that file.

The page is already at ``weekly/drafts/{secret}/index.html`` (the address
``/weekly/drafts/{secret}``). This reads that HTML and prints it with
:func:`app.documents.pdf.print_pdf`, the same print a run uses, then PUTs
``report.pdf`` next to it. The page is not built again, and nothing else is written.
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from app.documents.pdf import page_count, print_pdf
from app.infra.storage.base import FileStore, public_link, report_storage
from app.shared.errors import ExternalAPIError, QueueRuleError

# The same type store.py writes for a run's PDF.
PDF = "application/pdf"
_DRAFT = re.compile(r"weekly/drafts/[a-z2-7]{24}")


def draft_folder(page: str) -> str:
    """``weekly/drafts/{secret}`` from a folder or from the page's own address."""
    text = page.strip()
    if "://" in text:
        text = urlsplit(text).path
    text = text.strip("/")
    if text.endswith("/index.html"):
        text = text[:-len("/index.html")]
    if not _DRAFT.fullmatch(text):
        raise QueueRuleError(f"{page!r} is not a weekly draft page")
    return text


async def reprint(page: str, *, force: bool = bool(), store: FileStore | None = None) -> dict[str, Any]:
    """Print the stored draft ``page`` and PUT only its ``report.pdf``.

    An existing PDF is left in place unless ``force``. ``page`` is the draft folder
    (``weekly/drafts/{secret}``) or the address of that page.
    """
    folder = draft_folder(page)
    store = store or report_storage()
    page_key, pdf_key = f"{folder}/index.html", f"{folder}/report.pdf"
    replaced = await store.exists(pdf_key)
    if replaced and not force:
        raise QueueRuleError(f"{pdf_key} is already stored; pass --force to print it again")
    try:
        html = (await store.get(page_key)).decode("utf-8")
    except ExternalAPIError as exc:
        raise QueueRuleError(f"there is no stored page at {page_key}: {exc}") from exc
    except UnicodeError as exc:
        raise QueueRuleError(f"the stored page at {page_key} is not UTF-8") from exc
    pdf = await print_pdf(html)
    await store.put(pdf_key, pdf, PDF)
    link = public_link(folder)
    return {"prefix": folder, "pdf": pdf_key, "pdf_link": f"{link}/report.pdf",
            "pages": page_count(pdf), "bytes": len(pdf), "replaced": replaced}
