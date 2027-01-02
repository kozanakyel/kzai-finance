"""Editorial boundary: aggregate only, constrain copy, and never block delivery on a model."""
from __future__ import annotations

import asyncio
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.crowd.compute import order_kind
from app.documents.daily_mail import _strip
from app.documents.night import Market
from app.infra.llm import night_note
from app.shared.logger import get_logger

logger = get_logger("runs.night_note")
VERSION = "night-v1"
PROMPT = Path(__file__).with_name("night_note.txt")
SLOT = re.compile(r"\{([A-Z0-9]+)\.([a-z]+)\}")


class Copy(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=8, max_length=65)
    note: str = Field(min_length=40, max_length=550)


def aggregates(day: date, markets: list[Market]) -> dict:
    data = {}
    for symbol, raw, history, _ in markets:
        if raw is None:
            continue
        run = raw["run"]
        people = raw["people"]
        outlook = Counter(p.get("outlook_tomorrow") for p in people)
        prior = [v for d, v in _strip(day, raw, history)
                 if str(day - timedelta(days=6)) <= d < str(day) and v in ("bullish", "bearish", "neutral")]
        values = dict(buyers=run["heads_buy"], sellers=run["heads_sell"], held=run["heads_hold"],
                      flow=f"{run['flow_ratio']:+.2%}", verdict=run["verdict"], prior=prior,
                      automatic=sum(order_kind(p) in ("schedule", "rule") for p in people))
        if any(outlook[k] for k in ("up", "down", "flat", "unsure")):
            values.update({k: outlook[k] for k in ("up", "down", "flat", "unsure")})
        data[symbol.removesuffix("USDT")] = values
    return data


def validate(answer: str, data: dict) -> Copy:
    copy = Copy.model_validate_json(answer)
    plain = copy.title + " " + SLOT.sub("", copy.note)
    if not SLOT.search(copy.note) or not 25 <= len(copy.note.split()) <= 65:
        raise ValueError("the note needs a figure and 25 to 65 words")
    for ticker in re.findall(r"\b[A-Z][A-Z0-9]+\b", plain):
        if ticker not in data:
            raise ValueError(f"{ticker} is not one of the tickers")
    for ticker in data:
        plain = re.sub(rf"\b{re.escape(ticker)}\b", "", plain)
    if found := re.search(r"[{}<>\d%$#*_\[\]\r\n]|https?:|www\.|\b(?:should|recommend|guaranteed)\b", plain, re.I):
        raise ValueError(f"{found[0]!r} is not allowed outside a slot, and the title takes no slots")

    def resolve(match: re.Match) -> str:
        ticker, field = match.groups()
        value = data.get(ticker, {}).get(field)
        if value is None or field in ("prior", "verdict") or not re.search(rf"\b{re.escape(ticker)}\b", copy.note):
            raise ValueError(f"{match[0]} is not a figure the note may use")
        return str(value)

    return Copy(title=copy.title, note=SLOT.sub(resolve, copy.note))


async def write(day: date, markets: list[Market]) -> tuple[Copy | None, str]:
    try:
        data = aggregates(day, markets)
        if data:
            instructions = PROMPT.read_text(encoding="utf-8")
            payload = json.dumps(data, separators=(",", ":"))
            for key in night_note.routes():
                try:
                    async with asyncio.timeout(90):
                        answer = await night_note.request(key, instructions, payload)
                    return validate(answer, data), key
                except Exception as exc:
                    logger.warning("Night note %s unavailable (%s)", key, type(exc).__name__)
    except Exception as exc:
        logger.warning("Night note unavailable (%s)", type(exc).__name__)
    return None, "template"
