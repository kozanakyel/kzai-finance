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
from app.kzai.temperaments import LABELS
from . import editor

VERSION = "field-notes-v3"
# The site shows the same list: EDITOR_SECTIONS in kzai-site/src/lib/brief.ts.
SECTIONS = ("front_page", "coin_news", "macro_economic", "markets", "geopolitical_global")
WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
ABSOLUTE = re.compile(r"\b(?:nobody|none|nothing|all|every\w*|no trades?)\b", re.I)


class Item(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    headline: str = Field(min_length=8, max_length=100)
    dek: str = Field(min_length=20, max_length=500)
    story_type: Literal["news", "contrast", "orders", "social", "quiet"]
    sources: list[str] = Field(max_length=len(SECTIONS))


def money(usd: float) -> str:
    """An amount as a reader says it: 98203.24 -> "about $98,000"."""
    usd = float(f"{abs(usd):.2g}")
    return f"about ${usd / 1e6:g} million" if usd >= 1e6 else f"about ${usd:,.0f}"


def figures(raw: dict, base: dict) -> dict:
    """One coin's close as named figures. Amounts are rounded, and every automatic order carries
    its rule (``stopsellers``), so the copy can say who started a trade."""
    run, people, split = raw["run"], raw["people"], raw.get("flow_split") or {}
    facts = {k: base[k] for k in ("buyers", "sellers", "up", "down", "flat", "unsure") if k in base}
    if all(p.get("order_source") for p in people):
        facts["held"] = sum(p["action"] == "HOLD" and p["order_source"] == "decision" for p in people)
        facts["asleep"] = sum(p["order_source"] == "asleep" for p in people)
    if isinstance(raw.get("messages"), list):
        facts["messages"] = sum(m.get("kind") == "dm" for m in raw["messages"])
    parts = [("", run)]
    if split.get("rules"):
        parts += [("fresh", split.get("own") or {}), *((re.sub("_(loss|sell|buy)$", "", r["rule"]).replace("_", ""), r)
                                                     for r in split["rules"])]
    for name, part in parts:
        for heads, orders, usd, amount in (("buyers", "n_buys", "buy_usd", "bought"), ("sellers", "n_sells", "sell_usd", "sold")):
            if part.get(orders):
                facts[name + heads] = part[orders]
            if part.get(usd):
                facts[name + amount] = money(part[usd])
    if run.get("buy_usd") and run.get("sell_usd") and run.get("net_flow_usd"):
        facts["netbuying" if run["net_flow_usd"] > 0 else "netselling"] = money(run["net_flow_usd"])
    # Match each fresh action to that same investor's outlook at this close.
    # Missing outlooks stay in the denominator, never in the unsure count.
    for action in ("buy", "sell", "hold"):
        group = [p for p in people if p.get("order_source") == "decision"
                 and p.get("action") == action.upper()]
        if group:
            facts[action + "group"] = len(group)
            for outlook in ("up", "down", "flat", "unsure"):
                count = sum(p.get("outlook_tomorrow") == outlook for p in group)
                if count:
                    facts[action + outlook] = count
    return facts


def absolutes(coin: str, facts: dict, raw: dict) -> list[str]:
    """Every "nobody" and "all" this close supports, in the only wording the copy may use."""
    own = (raw.get("flow_split") or {}).get("own")
    fresh = own["n_buys"] + own["n_sells"] if own else None
    true = []
    if not facts["buyers"] + facts["sellers"]:
        true.append("nobody traded")
    else:
        true += ["nobody else traded", "nobody placed a fresh order"] if fresh == 0 else []
        true += [f"nobody {did}" for side, did in (("buyers", "bought"), ("sellers", "sold")) if not facts[side]]
    true += [f"nobody expected a {move}" for view, move in (("up", "rise"), ("down", "fall")) if facts.get(view) == 0]
    if fresh == 0 and facts.get("held"):
        true.append(f"all {{{coin}.held}} who made a decision chose to hold")
    for side, action in (("buyers", "BUY"), ("sellers", "SELL")):
        kinds = {p.get("archetype") for p in raw["people"] if p.get("action") == action}
        if facts[side] > 2 and len(kinds) == 1 and kinds <= LABELS.keys():
            true.append(f"all {{{coin}.{side}}} {side} were {LABELS[kinds.pop()]}")
    return true


def story(paper: dict, section: str) -> str | None:
    """A section's stored headline. A front page without one opens with its first item, the same
    story the cover draws (.github/scripts/morning_cover.py)."""
    title = ((paper.get("headlines") or {}).get(section) or {}).get("headline")
    if not title and section == "front_page":
        first = ((paper.get("digest") or {}).get(section) or "").strip().split("\n\n", 1)[0].split(" [", 1)[0]
        title = first.replace("**", "").strip().partition(". ")[0]
    return title


async def packet(day, symbol, raw, base):
    people = raw["people"]
    facts = figures(raw, base)
    news = {}
    try:
        async with asyncio.timeout(6):
            _, paper = await kzai_get("newspaper", day, symbol=symbol)
        if paper["date"] == str(day) and paper.get("symbol", symbol) == symbol:
            for section in SECTIONS:
                title = story(paper, section)
                if isinstance(title, str) and title.strip():
                    count = sum(any(e.get("source") == "my_pages." + section
                                    for e in p.get("evidence") or []) for p in people)
                    news[section] = dict(headline=title[:185], citing=count)
    except Exception as exc:
        editor.logger.warning("Paper unavailable for %s (%s)", symbol, type(exc).__name__)
    return dict(facts=facts, absolutes=absolutes(symbol.removesuffix("USDT"), facts, raw), news=news)


def render(ticker, value, packets):
    item = Item.model_validate(value)
    facts, news = packets[ticker]["facts"], packets[ticker]["news"]
    text = item.headline + " " + item.dek
    if not editor.SLOT.search(text):
        raise ValueError("no figure from the record")
    if not set(item.sources) <= news.keys() or (item.story_type == "news" and not item.sources):
        raise ValueError(f"sources may only be {sorted(news)}, and a news story needs one")
    if bool(item.sources) != bool(re.search(r"\b(?:paper|front page)\b", text, re.I)):
        raise ValueError("news must name the paper in the text and its section in sources, or neither")
    for claim in sorted(packets[ticker]["absolutes"], key=len, reverse=True):
        text = re.sub(re.escape(claim), "", text, flags=re.I)
    if found := ABSOLUTE.search(text):
        raise ValueError(f"{found[0]!r} is allowed only in a sentence copied from absolutes. Say it without that word")
    plain = editor.SLOT.sub("", item.headline + " " + item.dek)
    if found := re.search(r"[{}<>\d%$#*_@\[\]\r\n]|https?:|www\.|\b(?:should|recommend|guaranteed|cited|citations?|one|two|three|four|five|six|seven|eight|nine|ten|dozen|held directly|direct hold\w*|voluntary|(?:buyers|sellers) outweigh\w*)\b", plain, re.I):
        raise ValueError(f"{found[0]!r} is not allowed in the text, and every number must be a slot")
    for coin, name in {"BTC": "Bitcoin", "ETH": "Ethereum", "STRK": "Starknet",
                       **{k: k for k in packets if k not in ("BTC", "ETH", "STRK")}}.items():
        if coin != ticker and re.search(rf"\b({coin}|{name})\b", plain, re.I):
            raise ValueError(f"{name} is another market")

    def fill(match):
        coin, field = match.groups()
        if coin != ticker or not facts.get(field):
            raise ValueError(f"{match[0]} is not a figure of this market, or is zero")
        value = facts[field]
        if not isinstance(value, int) or value >= len(WORDS):
            return str(value)
        opens = re.search(r"(?:^|[.!?] )$", match.string[:match.start()])
        return WORDS[value].capitalize() if opens else WORDS[value]

    headline = editor.SLOT.sub(fill, item.headline)
    dek = editor.SLOT.sub(fill, item.dek)
    if len(headline) > 75 or len(dek.split()) > 55:
        raise ValueError("the headline passes 75 characters or the dek 55 words")
    return dict(headline=headline, dek=dek, story_type=item.story_type,
                sections={s: news[s]["citing"] for s in item.sources})


def parse_answer(text: str) -> dict:
    """Accept a single fenced JSON object, never extract fragments from prose."""
    fence = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.I | re.S)
    result = json.loads(fence.group(1) if fence else text)
    if not isinstance(result, dict):
        raise ValueError("expected an edition object")
    return result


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
            inputs = dict(close=str(day), markets=packets, mailFacts=data)
            for key in routes:
                try:
                    rejected = {}
                    # The second request returns what failed the checks to the same model, with the reason.
                    for payload in (inputs, inputs | {"rejected": rejected}):
                        async with asyncio.timeout(90):
                            result = parse_answer(await night_note.request(key, prompt, json.dumps(payload)))
                        rejected.clear()
                        for name in ["MAIL"] * (opening is None) + [c for c in pages if pages[c]["source"] == "template"]:
                            try:
                                if name == "MAIL":
                                    opening, source = editor.validate(json.dumps(result.get(name, result)), data), key
                                else:
                                    pages[name] = dict(render(name, result.get(name), packets), source=key)
                            except (ValueError, KeyError) as exc:
                                rejected[name] = dict(answer=result.get(name), problem=str(exc)[:400])
                                editor.logger.warning("Copy for %s from %s rejected: %s", name, key, rejected[name]["problem"])
                        if not rejected:
                            return opening, source, pages
                except Exception as exc:
                    editor.logger.warning("Edition route failed (%s)", type(exc).__name__)
    except Exception as exc:
        editor.logger.warning("Edition unavailable (%s)", type(exc).__name__)
    return opening, source, pages
