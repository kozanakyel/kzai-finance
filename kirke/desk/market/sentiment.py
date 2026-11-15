"""Mood outside the simulation: the Fear and Greed index and crypto headlines."""
from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

from desk.evidence.log import Datum
from desk.infra import http
from desk.shared.errors import ExternalAPIError

FEEDS = {"CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/", "The Block": "https://www.theblock.co/rss.xml",
         "Decrypt": "https://decrypt.co/feed"}


def _clean(value: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", value or "")).strip()


def parse_rss(xml: str, feed: str) -> list[dict]:
    items = []
    for item in ElementTree.fromstring(xml).iter("item"):
        published = None
        if item.findtext("pubDate"):
            try:
                published = parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc).isoformat()
            except (TypeError, ValueError):
                published = None
        items.append({"feed": feed, "title": _clean(item.findtext("title")), "url": (item.findtext("link") or "").strip(),
                      "published_at": published, "summary": _clean(item.findtext("description"))})
    return items


async def get_news(keyword: str | None = None, limit: int = 10) -> Datum:
    """Latest crypto headlines from CoinDesk, The Block and Decrypt, newest first, optionally
    only those mentioning ``keyword``. Headlines are claims to weigh, not facts."""
    async def one(name: str, url: str) -> list[dict]:
        return parse_rss(await http.get_text(url), name)

    results = await asyncio.gather(*[one(n, u) for n, u in FEEDS.items()], return_exceptions=True)
    failed = [name for name, r in zip(FEEDS, results) if isinstance(r, BaseException)]
    if len(failed) == len(FEEDS):
        raise ExternalAPIError("All news feeds failed")
    needle = keyword.lower() if keyword else None
    items = [i for r in results if not isinstance(r, BaseException) for i in r
             if not needle or needle in f"{i['title']} {i['summary']}".lower()]
    items.sort(key=lambda i: i["published_at"] or "", reverse=True)
    return Datum("News RSS (CoinDesk, The Block, Decrypt)", None,
                 {"keyword": keyword, "failed_feeds": failed, "items": items[:limit]})


async def get_fear_greed(days: int = 7) -> Datum:
    """The Crypto Fear and Greed index, today first. 0 is extreme fear, 100 is extreme greed."""
    answer = await http.get_json("https://api.alternative.me/fng/", params={"limit": days})
    return Datum("Alternative.me Fear and Greed", "https://alternative.me/crypto/fear-and-greed-index/", {"days": [
        {"date": datetime.fromtimestamp(int(d["timestamp"]), tz=timezone.utc).date().isoformat(),
         "value": int(d["value"]), "label": d["value_classification"]} for d in answer["data"]]})
