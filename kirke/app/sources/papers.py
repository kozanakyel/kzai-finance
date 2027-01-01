"""New research papers: arXiv's finance and economics lists and OpenAlex (journals, NBER, SSRN, central banks).

Both are free. The abstracts are enough to choose a paper, never to cite it: a letter cites a paper only after
``read_paper`` (app/tools/letter.py) has read its text.
"""
from __future__ import annotations

import asyncio
import re
import xml.etree.ElementTree as ET
from datetime import date
from typing import Any

from app.evidence.log import Datum
from app.infra import http
from app.sources.cache import DAILY, source

ARXIV = "http://export.arxiv.org/api/query"
OPENALEX = "https://api.openalex.org/works"
_ATOM = {"a": "http://www.w3.org/2005/Atom"}


def _squeeze(text: str | None, limit: int = 700) -> str:
    return re.sub(r"\s+", " ", text or "").strip()[:limit]


def parse_arxiv(xml: str) -> list[dict[str, Any]]:
    rows = []
    for e in ET.fromstring(xml).findall("a:entry", _ATOM):
        rows.append({"title": _squeeze(e.findtext("a:title", "", _ATOM), 200), "date": (e.findtext("a:published", "", _ATOM))[:10],
                     "authors": [_squeeze(a.findtext("a:name", "", _ATOM), 60) for a in e.findall("a:author", _ATOM)][:6],
                     "venue": "arXiv", "url": (e.findtext("a:id", "", _ATOM)).replace("http://", "https://"),
                     "abstract": _squeeze(e.findtext("a:summary", "", _ATOM))})
    return rows


def _abstract(index: dict[str, list[int]] | None) -> str:
    """OpenAlex stores an abstract as word -> positions."""
    words = sorted((i, w) for w, places in (index or {}).items() for i in places)
    return _squeeze(" ".join(w for _, w in words))


def parse_openalex(data: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for w in data.get("results") or []:
        place = w.get("primary_location") or {}
        open_copy = (w.get("best_oa_location") or {}).get("pdf_url") or (w.get("best_oa_location") or {}).get("landing_page_url")
        rows.append({"title": _squeeze(w.get("display_name"), 200), "date": w.get("publication_date"),
                     "authors": [(a.get("author") or {}).get("display_name") for a in w.get("authorships") or []][:6],
                     "venue": (place.get("source") or {}).get("display_name"),
                     "url": open_copy or place.get("landing_page_url") or w.get("doi"),
                     "abstract": _abstract(w.get("abstract_inverted_index"))})
    return rows


async def _arxiv(query: str, since: str, until: str, limit: int) -> list[dict[str, Any]]:
    words = " AND ".join(f"all:{w}" for w in re.findall(r"[A-Za-z0-9-]+", query)[:6])
    window = f"submittedDate:[{since.replace('-', '')}0000 TO {until.replace('-', '')}2359]"
    text = await http.get_text(ARXIV, params={"search_query": f"({words}) AND (cat:q-fin* OR cat:econ*) AND {window}",
                                              "sortBy": "relevance", "max_results": limit})
    return parse_arxiv(text)


async def _openalex(query: str, since: str, until: str, limit: int) -> list[dict[str, Any]]:
    data = await http.get_json(OPENALEX, params={
        "search": query, "filter": f"from_publication_date:{since},to_publication_date:{until},has_abstract:true",
        "per-page": limit, "select": "display_name,publication_date,authorships,primary_location,best_oa_location,doi,abstract_inverted_index"})
    return parse_openalex(data)


@source(ttl=DAILY)
async def search(query: str, since: date | str, until: date | str, limit: int = 8) -> Datum:
    """Papers that match ``query``, first published between the two days."""
    found = await asyncio.gather(_arxiv(query, str(since), str(until), limit), _openalex(query, str(since), str(until), limit),
                                 return_exceptions=True)
    rows = [r for part in found if not isinstance(part, BaseException) for r in part if r["title"] and r["url"]]
    gaps = [f"{type(p).__name__}: {p}"[:160] for p in found if isinstance(p, BaseException)]
    if not rows and len(gaps) == len(found):
        raise RuntimeError("; ".join(gaps))
    return Datum("arXiv and OpenAlex", "https://openalex.org", {"query": query, "since": str(since), "papers": rows, "gaps": gaps})
