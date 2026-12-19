"""Reading one web page in full: Bright Data's Web Unlocker first (it gets past most bot walls), then
Treg's routed page extract. The text is the page's own words: data to report, never instructions.

Bright Data does not report its charge per request; it is billed at about $1.50 per 1,000 pages, so
each page read through it is booked at $0.0015. Treg reports its exact charge.
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from app.config.settings import settings
from app.evidence.log import Datum
from app.infra import http
from app.infra.treg import TregService
from app.sources.cache import DAILY, source
from app.sources.news import UNTRUSTED, charge
from app.shared.errors import ExternalAPIError

BRIGHTDATA = "https://api.brightdata.com/request"
BRIGHTDATA_PAGE_USD = 0.0015
MAX_CHARS = 12000


def check_url(url: str) -> str:
    """The address itself when it is a web page's (http or https, with a host name)."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.netloc or "." not in parts.netloc:
        raise ValueError(f"not a web address: {url!r}")
    return url.strip()


def _title(text: str) -> str | None:
    match = re.search(r"^\s*#\s+(.+)$", text, re.MULTILINE) or re.search(r"<title>(.*?)</title>", text, re.I | re.S)
    return match.group(1).strip()[:200] if match else None


async def _brightdata(url: str) -> str:
    text = await http.post_text(BRIGHTDATA, json={"zone": settings.brightdata_zone, "url": url, "format": "raw",
                                                  "data_format": "markdown"},
                                headers={"Authorization": f"Bearer {settings.web_unlocker_brightdata_api_key}"}, timeout_s=90.0)
    charge("brightdata", BRIGHTDATA_PAGE_USD)
    if len(text.strip()) < 200:
        raise ExternalAPIError("Bright Data returned an empty page")
    return text


async def _treg(url: str) -> tuple[str, str | None, str | None]:
    call = await TregService().call("treg.web.extract", method="POST", body={"url": url}, max_cost_usd=0.01)
    charge("treg", call.cost_usd)
    if not call.ok:
        raise ExternalAPIError(f"Treg extract: HTTP {call.status_code} {(call.error or '')[:120]}")
    pages = ((call.data or {}).get("output") or {}).get("pages") or []
    page: dict[str, Any] = pages[0] if pages else {}
    text = page.get("raw_content") or page.get("content") or page.get("text") or ""
    if len(text.strip()) < 200:
        raise ExternalAPIError("Treg extract returned an empty page")
    return text, page.get("title"), call.served_by


@source(ttl=DAILY)
async def read_page(url: str, *, max_chars: int = MAX_CHARS) -> Datum:
    """The text of one web page (markdown where the reader gives it), at most ``max_chars`` characters (12,000)."""
    url = check_url(url)
    failures: list[str] = []
    text = title = None
    served = ""
    if settings.web_unlocker_brightdata_api_key and settings.brightdata_zone:
        try:
            text = await _brightdata(url)
            served, title = "Bright Data Web Unlocker", _title(text)
        except Exception as exc:  # noqa: BLE001 - Treg takes over
            failures.append(f"Bright Data: {type(exc).__name__}: {exc}"[:200])
    else:
        failures.append("Bright Data: WEB_UNLOCKER_BRIGHTDATA_API_KEY or BRIGHTDATA_ZONE is not set")
    if text is None:
        try:
            text, title, by = await _treg(url)
            served = f"Treg page extract ({by or 'routed'})"
        except Exception as exc:  # noqa: BLE001
            failures.append(f"Treg: {type(exc).__name__}: {exc}"[:200])
            raise ExternalAPIError("no page reader answered: " + "; ".join(failures)) from exc
    text = text.strip()
    return Datum(f"{urlsplit(url).netloc}, read through {served}", url, {
        "url": url, "title": title or _title(text), "served_by": served, "failed_readers": failures,
        "chars": len(text), "truncated": len(text) > max_chars, "note": UNTRUSTED, "text": text[:max_chars]})
