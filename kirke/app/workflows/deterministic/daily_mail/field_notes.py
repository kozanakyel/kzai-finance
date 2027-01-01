"""Freeze public copy alongside the private night letter. Never publish the envelope."""
import asyncio
import json
import re
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.documents.night import Market
from app.infra.llm import night_note
from app.kzai.client import kzai_get
from . import editor

VERSION = "field-notes-v1"
SECTIONS = ("coin_news", "macro_economic", "markets", "geopolitical_global")


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    headline: str = Field(min_length=8, max_length=100)
    dek: str = Field(min_length=20, max_length=500)
    story_type: Literal["news", "contrast", "orders", "social", "quiet"]
    sources: list[str] = Field(max_length=4)
    observation: str


async def packet(day, symbol, raw, base):
    facts = {k: v for k, v in base.items() if k not in ("held", "automatic", "prior", "verdict")}
    people = raw["people"]
    if all(p.get("order_source") for p in people):
        facts["held"] = sum(p["action"] == "HOLD" and p["order_source"] == "decision" for p in people)
    if isinstance(raw.get("messages"), list):
        facts["messages"] = sum(m.get("kind") == "dm" for m in raw["messages"])
    split = raw.get("flow_split") or {}
    for name, amount in (("net", raw["run"].get("net_flow_usd")),
                         ("voluntary", split.get("own", {}).get("net_usd")),
                         ("automatic", split.get("automatic", {}).get("net_usd"))):
        if isinstance(amount, (int, float)):
            facts[name] = f"{amount:+,.2f} USD"
    news = {}
    try:
        async with asyncio.timeout(6):
            _, paper = await kzai_get("newspaper", day, symbol=symbol)
        if paper["date"] == str(day) and paper.get("symbol", symbol) == symbol:
            for section in SECTIONS:
                title = (paper["headlines"].get(section) or {}).get("headline")
                if isinstance(title, str) and title.strip():
                    count = sum(any(e.get("source") == "my_pages." + section
                                    for e in p.get("evidence") or []) for p in people)
                    news[section] = dict(headline=title[:185], citing=count)
    except Exception as exc:
        editor.logger.warning("Paper unavailable for %s (%s)", symbol, type(exc).__name__)
    return dict(facts=facts, news=news)


def render(ticker, value, packets):
    item = Item.model_validate(value)
    facts, news = packets[ticker]["facts"], packets[ticker]["news"]
    if (not editor.SLOT.fullmatch(item.observation) or item.observation not in item.dek
            or not set(item.sources) <= news.keys() or (item.story_type == "news" and not item.sources)):
        raise ValueError("Unverified observation or source")
    plain = editor.SLOT.sub("", item.headline + " " + item.dek)
    if re.search(r"[{}<>\d%$#*_@\[\]\r\n]|https?:|www\.|\b(?:should|recommend|guaranteed|cited|citations?|one|two|three|four|five|six|seven|eight|nine|ten|dozen)\b", plain, re.I):
        raise ValueError("Unexpected free text")
    for coin, name in {"BTC": "Bitcoin", "ETH": "Ethereum", "STRK": "Starknet",
                       **{k: k for k in packets if k not in ("BTC", "ETH", "STRK")}}.items():
        if coin != ticker and re.search(rf"\b({coin}|{name})\b", plain, re.I):
            raise ValueError("Other market")

    def fill(match):
        coin, field = match.groups()
        if coin != ticker:
            raise ValueError("Other market")
        return str(facts[field])

    headline = editor.SLOT.sub(fill, item.headline)
    dek = editor.SLOT.sub(fill, item.dek)
    if len(headline) > 75 or len(dek.split()) > 55:
        raise ValueError("Too long")
    return dict(headline=headline, dek=dek, story_type=item.story_type,
                sections={s: news[s]["citing"] for s in item.sources})


async def edition(day: date, markets: list[Market]):
    try:
        data = editor.aggregates(day, markets)
    except Exception as exc:
        editor.logger.warning("Invalid editorial inputs (%s)", type(exc).__name__)
        return None, "template", {}
    pages = {}
    opening, source = None, "template"
    if not data:
        return opening, source, pages
    for coin, facts in data.items():
        buyers = "buyer" if facts["buyers"] == 1 else "buyers"
        sellers = "seller" if facts["sellers"] == 1 else "sellers"
        pages[coin] = dict(headline=f"{coin} at the close", story_type="summary", sections={},
                           dek=f"The simulation recorded {facts['buyers']} {buyers} and {facts['sellers']} {sellers}, including automatic trades. Net flow was {facts['flow']} of equity.",
                           source="template")
    try:
        routes = night_note.routes()
        if routes:
            packets = dict(zip(data, await asyncio.gather(*(
                packet(day, s, raw, data[s.removesuffix("USDT")]) for s, raw, _, _ in markets if raw
            )), strict=True))
            prompt = Path(__file__).with_suffix(".txt").read_text()
            payload = json.dumps(dict(close=str(day), markets=packets, mailFacts=data))
            for key in routes:
                try:
                    async with asyncio.timeout(90):
                        result = json.loads(await night_note.request(key, prompt, payload))
                    if opening is None:
                        try:
                            opening = editor.validate(json.dumps(result.get("MAIL", result)), data)
                            source = key
                        except (ValueError, KeyError):
                            pass
                    for coin in pages:
                        if pages[coin]["source"] == "template":
                            try:
                                pages[coin] = dict(render(coin, result[coin], packets), source=key)
                            except (ValueError, KeyError):
                                pass
                    if opening and all(p["source"] != "template" for p in pages.values()):
                        break
                except Exception as exc:
                    editor.logger.warning("Edition route failed (%s)", type(exc).__name__)
    except Exception as exc:
        editor.logger.warning("Edition unavailable (%s)", type(exc).__name__)
    return opening, source, pages
