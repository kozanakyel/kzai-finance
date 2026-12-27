"""Where a run's files go in R2, and how a weekly draft becomes an issue.

A draft page and its PDF go to an unlisted address: a weekly to ``weekly/drafts/{secret}/``, an
answer to ``answers/{code}/{secret}/``. The run's record goes to ``runs/{run_id}/``, which the site
never serves: the publication, every evidence row, the desks' findings and the cost. The chart files
are there already (``draw_chart`` wrote them); nothing here draws.

Publishing copies a weekly draft to ``weekly/{n}/`` and puts the issue at the top of
``weekly/index.json``, the list the site shows at /weekly.
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import TYPE_CHECKING, Any

from app.documents.citations import refuse_unpublished
from app.documents.render import plain
from app.documents.types import PRINTED_TIERS, Publication
from app.infra.storage.base import (WEEKLY_INDEX, FileStore, answer_prefix, public_link, weekly_draft_prefix,
                                    weekly_issue_prefix)
from app.shared.clock import utcnow

if TYPE_CHECKING:
    from app.runtime.state import RunState

HTML = "text/html; charset=utf-8"
PDF = "application/pdf"
JSON = "application/json; charset=utf-8"
_ISSUE_META = re.compile(r'<meta name="kirke:issue" content="(\d+)">')
_DRAFT = re.compile(r"^weekly/drafts/[a-z2-7]{8,64}$")
ENTRY_FIELDS = ("title", "dek", "window_start", "window_end")


def _json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, indent=1, default=str).encode("utf-8")


def draft_prefix(state: "RunState", secret: str, code: str | None = None) -> str:
    """The unlisted folder of a run's page: the weekly's draft, or the answer in the asker's folder."""
    if state.kind == "weekly":
        return weekly_draft_prefix(secret)
    if not code:
        raise ValueError("an answer is stored in the asker's folder: pass their code")
    return answer_prefix(code, secret)


def draft_links(state: "RunState", secret: str, code: str | None = None, *, base: str | None = None) -> dict[str, str]:
    """The page's address and its PDF's, known before the page is rendered (the page links its PDF)."""
    prefix = draft_prefix(state, secret, code)
    link = public_link(prefix, base)
    return {"prefix": prefix, "link": link, "pdf_link": f"{link}/report.pdf"}


def evidence_rows(state: "RunState") -> list[dict[str, Any]]:
    """Every evidence row of the run, whole, oldest first."""
    return [{"id": row.key, "kind": row.kind, "source": row.source, "url": row.url,
             "retrieved_at": row.retrieved_at.isoformat(), "data": row.data}
            for _, row in sorted(state.log.rows.items())]


async def store_draft(state: "RunState", publication: Publication, html: str, pdf: bytes | None = None, *,
                      secret: str, code: str | None = None, base: str | None = None) -> dict[str, str | None]:
    """Store a run's page (and PDF, for a weekly or a printed tier) at its unlisted address, and the
    run's record under ``runs/{run_id}/``. The page and the record go up first and the PDF after
    them, so a failed PDF leaves the page in place. ``secret`` is the run's own secret; ``code`` is
    the asker's folder code (answers only). Returns every key written and the links to the page
    and its PDF."""
    prefix = draft_prefix(state, secret, code)
    refuse_unpublished(html, pdf, where=f"draft {prefix}")
    printed = state.kind == "weekly" or publication.tier in PRINTED_TIERS
    keys: dict[str, str | None] = {
        "prefix": prefix, "page": f"{prefix}/index.html", "pdf": f"{prefix}/report.pdf" if pdf and printed else None,
        "publication": f"{state.prefix}/publication.json", "evidence": f"{state.prefix}/evidence.json",
        "findings": f"{state.prefix}/findings.json", "cost": f"{state.prefix}/cost.json",
    }
    findings = {desk: report.model_dump(mode="json") if hasattr(report, "model_dump") else report
                for desk, report in state.fact_pool.items()}
    writes = [state.store.put(keys["page"], html.encode("utf-8"), HTML),
              state.store.put(keys["publication"], _json(publication.model_dump(mode="json")), JSON),
              state.store.put(keys["evidence"], _json(evidence_rows(state)), JSON),
              state.store.put(keys["findings"], _json(findings), JSON),
              state.store.put(keys["cost"], _json(state.cost.as_dict()), JSON)]
    await asyncio.gather(*writes)
    pdf_key = keys["pdf"]
    if pdf_key is not None and pdf is not None:
        await state.store.put(pdf_key, pdf, PDF)
    link = public_link(prefix, base)
    return {**keys, "link": link, "pdf_link": f"{link}/report.pdf" if keys["pdf"] else None}


def issue_entry(publication: Publication, state: "RunState") -> dict[str, str]:
    """What the list of issues shows for a weekly: its title, dek and week, as plain text."""
    return {"title": plain(publication.title), "dek": plain(publication.dek),
            "window_start": str(state.window_start), "window_end": str(state.window_end)}


async def read_index(store: FileStore) -> list[dict[str, Any]]:
    """The published issues, newest first; empty before the first."""
    if not await store.exists(WEEKLY_INDEX):
        return []
    data = json.loads((await store.get(WEEKLY_INDEX)).decode("utf-8"))
    return list(data.get("issues", []) if isinstance(data, dict) else data)


async def next_issue_number(store: FileStore) -> int:
    """The number the next issue takes: one after the newest published."""
    return max((int(i["number"]) for i in await read_index(store)), default=0) + 1


async def publish_issue(store: FileStore, draft_prefix: str, number: int, entry: dict[str, Any], *,
                        replace: bool = False, base: str | None = None) -> str:
    """Copy a weekly draft to ``weekly/{number}/`` and put it at the top of ``weekly/index.json``.
    Returns the issue's public address.

    The page is copied as it is, except that its own address (the draft's, in its PDF link) becomes
    the issue's. ``entry`` carries title, dek, window_start and window_end (``issue_entry`` makes
    it); number, url, pdf_url and published_at are set here. A number already in the index is
    refused unless ``replace``, and so is a draft printed under another issue number."""
    draft_prefix = draft_prefix.strip("/")
    if not _DRAFT.match(draft_prefix):
        raise ValueError(f"{draft_prefix!r} is not a weekly draft")
    if number < 1:
        raise ValueError("issue numbers start at 1")
    missing = [name for name in ENTRY_FIELDS if not entry.get(name)]
    if missing:
        raise ValueError(f"the index entry needs {', '.join(missing)}")
    issues = await read_index(store)
    if not replace and any(int(i.get("number", 0)) == number for i in issues):
        raise ValueError(f"issue {number} is already published; pass replace=True to put this draft in its place")
    page = (await store.get(f"{draft_prefix}/index.html")).decode("utf-8")
    printed_as = _ISSUE_META.search(page)
    if printed_as and int(printed_as.group(1)) != number:
        raise ValueError(f"the draft is printed as issue {printed_as.group(1)}, not {number}")
    pdf = await store.get(f"{draft_prefix}/report.pdf") if await store.exists(f"{draft_prefix}/report.pdf") else None
    refuse_unpublished(page, pdf, where=f"weekly draft {draft_prefix}")

    target = weekly_issue_prefix(number)
    published = page.replace(draft_prefix, target)
    refuse_unpublished(published, pdf, where=f"weekly issue {number}")
    await store.put(f"{target}/index.html", published.encode("utf-8"), HTML)
    has_pdf = pdf is not None
    if has_pdf:
        await store.put(f"{target}/report.pdf", pdf, PDF)
        from app.documents.pages import store_page_images

        await store_page_images(store, target, pdf)       # the home page's three-page fan
    url = public_link(target, base)
    item = {"number": number, **{name: str(entry[name]) for name in ENTRY_FIELDS},
            "published_at": str(entry.get("published_at") or utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")),
            "url": url, "pdf_url": f"{url}/report.pdf" if has_pdf else None}
    issues = sorted([i for i in issues if int(i.get("number", 0)) != number] + [item],
                    key=lambda i: int(i["number"]), reverse=True)
    await store.put(WEEKLY_INDEX, _json({"issues": issues}), JSON)
    return url
