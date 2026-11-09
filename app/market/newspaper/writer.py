"""The section writers: one Haiku call per section, reading only that section's searches.

No length limit and no one-line rule (owner, 2026-11-09): a section carries every event,
number, name and date its articles give, with the source named. Every source goes in whole;
a section whose articles are more than one call takes is written in parts, each part sees a
consecutive slice of every character, and the parts are joined in order. A part that fails is
tried once more; if it fails again the section is not written and the chain records why.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date

from app.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from app.config.pricing import usage_cost
from app.infra.services.tracing import report_llm_usage, traceable
from app.market.newspaper.newspaper_response import SourceResult
from app.shared.logger import get_logger

logger = get_logger("app.market.newspaper.writer")

# A day's full-text pages run about 2.1 characters a token (October 2026 measurement);
# 300,000 characters is about 140,000 tokens, inside one Haiku call.
CALL_INPUT_CHARS = 300_000
NULL = "NULL"

SECTION_BRIEFS: dict[str, str] = {
    "front_page": "the day's front page. One line per story, most important first: a headline, then one "
                  "sentence of what happened, then the source in brackets. Cover the economy, markets, "
                  "companies, technology and AI, politics, conflicts and crypto, as far as the articles go.",
    "macro_economic": "macro: central banks, inflation, jobs, growth, rates, bond yields, the dollar, liquidity.",
    "regulatory_political": "politics and regulation: laws, regulators, courts, elections and government "
                            "decisions that move markets, crypto regulation included.",
    "geopolitical_global": "geopolitics: wars, sanctions, trade and tariffs, China, energy and supply shocks.",
    "markets": "markets: stock markets (the Nasdaq 100, big tech, AI companies, earnings, company leaders), "
               "commodities, currencies, bonds and the whole crypto market.",
    "coin_news": "the coin's own news: its project, company, network, upgrades, listings, partnerships, legal cases.",
    "market_analysis": "flows and on-chain: ETF and fund flows, exchange flows, large holders, on-chain "
                       "activity, derivatives positioning.",
    "technical_trading": "technical: price levels, support and resistance, futures, options, liquidations.",
    "social_pulse": "social: what traders and the community are saying today, the loudest claims and the "
                    "mood, with the posts' authors and numbers as given.",
}

WRITER_SYSTEM_PROMPT = """You write one section of a daily newspaper read by people who trade and invest.

You receive the section's name and subject, the date, the coin when the section is a coin's
desk, and the section's search results: whole articles or posts.

Write the section from these sources only.
- No length limit. Carry every event, number, name, date and quote that bears on the section's
  subject. Group related items; the most important first.
- After each item, name its source in brackets: the publication or site, and the date.
- Never invent a number; write numbers exactly as the source gives them.
- Each source carries its publication date or "date unknown". The paper is for the date given;
  when an item is older than that day, say so with its date.
- Use nothing outside the sources. Neutral register: no advice, no predictions of your own.
- Plain text. Paragraphs separated by a blank line.
- If the sources hold nothing for this section's subject, answer exactly NULL."""


def split_sources(sources: list[dict], per_call: int = CALL_INPUT_CHARS) -> list[list[dict]]:
    """Every character of every source, in batches of at most ``per_call`` characters each.
    A source longer than one batch becomes consecutive parts (``source`` gets "part i/n")."""
    pieces: list[dict] = []
    for s in sources:
        text = s.get("content") or ""
        n = max(1, -(-len(text) // per_call))
        for k in range(n):
            name = s.get("source", "unknown") + (f" (part {k + 1}/{n})" if n > 1 else "")
            pieces.append({**s, "source": name, "content": text[k * per_call:(k + 1) * per_call]})
    batches: list[list[dict]] = [[]]
    size = 0
    for piece in pieces:
        if batches[-1] and size + len(piece["content"]) > per_call:
            batches.append([])
            size = 0
        batches[-1].append(piece)
        size += len(piece["content"])
    return batches


@dataclass
class Written:
    text: str | None
    cost_usd: float


class SectionWriter:
    """``write(section, ...)`` returns the section's text (``None`` when the sources hold nothing)."""

    def __init__(self, config: LLMModelServiceConfig | None = None) -> None:
        self.config = config or AI_SETTINGS.NEWSPAPER_WRITER_CONFIG

    async def _call(self, prompt: str) -> tuple[str, float]:
        svc = self.config.service
        raw = await svc.create_chat_completion(
            system_prompt=WRITER_SYSTEM_PROMPT, user_prompt=prompt, model=self.config.model,
            max_tokens=self.config.max_tokens,
            **({"reasoning_effort": self.config.reasoning_effort} if self.config.reasoning_effort else {}),
        )
        report_llm_usage(svc, self.config.model)
        getter = getattr(svc, "get_last_usage", None)
        usage = (getter() if callable(getter) else None) or {}
        key = getattr(svc, "answered_model", None) or f"anthropic:{self.config.model}"
        return raw, usage_cost(key, usage)

    @traceable(run_type="llm", name="newspaper_section_writer", tags=["newspaper_writer"], metadata={"version": "023"})
    async def write(self, section: str, report_date: date, sources: list[SourceResult], coin: dict | None = None) -> Written:
        items = [{"source": s.source_name or "unknown", "content": s.content or ""} for s in sources
                 if (s.content or "") and not (s.content or "").startswith("[ERROR]")]
        if not items:
            return Written(None, 0.0)
        head = {"section": section, "subject": SECTION_BRIEFS[section], "date": report_date.isoformat(), "coin": coin}
        texts: list[str] = []
        cost = 0.0
        for batch in split_sources(items):
            prompt = json.dumps({**head, "sources": batch}, ensure_ascii=False)
            for attempt in (1, 2):
                try:
                    raw, c = await self._call(prompt)
                    cost += c
                    break
                except Exception as exc:  # noqa: BLE001
                    logger.warning({"message": "newspaper_section_write_failed", "section": section,
                                    "attempt": attempt, "error": str(exc)})
                    if attempt == 2:
                        raise
            text = (raw or "").strip()
            if text and text != NULL:
                texts.append(text)
        return Written("\n\n".join(texts) or None, cost)


__all__ = ["CALL_INPUT_CHARS", "SECTION_BRIEFS", "WRITER_SYSTEM_PROMPT", "SectionWriter", "Written", "split_sources"]
