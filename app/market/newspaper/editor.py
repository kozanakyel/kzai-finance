"""The paper's two editors: they read what the day brought and write the searches.

The global editor reads the two discovery searches (whole articles) and writes one query per
global beat: the beat's standing subject plus the day's biggest story in that area (the company,
person, country or event by name). The desk editor reads the written front page and markets
section and writes the coin's four queries. Each query comes with a short version for TinyFish,
which matches only short queries. Both are PydanticAI agents on Haiku with a typed answer; the
examples in the prompts are placeholders, so there is nothing to copy (the old query prompt's
BTC example was copied word for word for months, and the Nvidia story never reached the paper).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Any

from pydantic import BaseModel
from pydantic_ai import Agent, PromptedOutput

from app.config.pricing import usage_cost
from app.infra.llm.enums import ClaudeModelEnums
from app.infra.llm.persona_agent import persona_model
from app.infra.services.tracing import report_generation, traceable
from app.market.newspaper.newspaper_response import SourceResult

EDITOR_MODEL_KEY = f"anthropic:{ClaudeModelEnums.HAIKU_5_5.value}"


class Search(BaseModel):
    query: str
    short: str


class GlobalQueries(BaseModel):
    macro_economic: Search
    regulatory_political: Search
    geopolitical_global: Search
    markets_equities: Search
    markets_broad: Search


class DeskQueries(BaseModel):
    coin_news: Search
    market_analysis: Search
    technical_trading: Search
    social_web: Search


def as_queries(answer: BaseModel) -> dict[str, tuple[str, str]]:
    return {k: (v.query, v.short) for k, v in answer}  # type: ignore[misc]


_RULES = """RULES
- One query per beat, in English, 8 to 20 keywords. It joins the beat's standing subject with the
  day's most important story for that beat, named: the company, person, country, product or event.
- When nothing in what you read belongs to a beat, write the beat's standing subject alone.
- No dates, months or years: the search is already limited to the day.
- "short" is 3 to 6 words, one topic, for a search engine that only matches short queries.
- The example below shows the shape only. Its angle brackets are placeholders; never copy them.
- Answer with the JSON object only."""

GLOBAL_EDITOR_PROMPT = f"""You are the editor of a daily global newspaper read by people who trade and invest.
You receive the day's discovery searches: whole articles about what happened today in the world.
Write the searches for the five beats of the global edition.

BEATS
- macro_economic: central banks, inflation, jobs, growth, interest rates, bond yields, the dollar, liquidity.
- regulatory_political: laws, regulators, courts, elections and government decisions that move markets,
  crypto regulation included.
- geopolitical_global: wars, sanctions, trade and tariffs, China, energy and supply shocks.
- markets_equities: US and world stock markets, the Nasdaq 100, big tech and AI companies, earnings,
  news about company leaders.
- markets_broad: commodities, currencies, bonds and the whole crypto market.

{_RULES}

SHAPE
{{"macro_economic": {{"query": "<standing subject> <the day's story: who did what>", "short": "<who> <what>"}},
 "regulatory_political": {{...}}, "geopolitical_global": {{...}}, "markets_equities": {{...}}, "markets_broad": {{...}}}}"""

DESK_EDITOR_PROMPT = f"""You are the editor of one coin's desk in a daily newspaper read by people who trade it.
You receive the coin (name, ticker, keywords) and today's front page and markets section.
Write the searches for the desk's four beats. Every query names the coin.

BEATS
- coin_news: the coin's own news: its project, company, network, upgrades, listings, partnerships,
  legal cases; and any story on today's front page that touches the coin.
- market_analysis: ETF and fund flows, exchange flows, large holders, on-chain activity, derivatives positioning.
- technical_trading: price levels, support and resistance, futures, options, liquidations.
- social_web: what traders and the community say about the coin today on forums, Reddit and X.

{_RULES}

SHAPE
{{"coin_news": {{"query": "<coin> <standing subject> <the day's story>", "short": "<coin> <topic>"}},
 "market_analysis": {{...}}, "technical_trading": {{...}}, "social_web": {{...}}}}"""


@dataclass
class EditorAnswer:
    queries: dict[str, tuple[str, str]]
    cost_usd: float
    answered_model: str


@traceable(run_type="llm", name="newspaper_editor", process_inputs=lambda i: {"user_prompt": i.get("user_prompt")},
           process_outputs=lambda a: a.queries)
async def _ask(output_type: type[BaseModel], system_prompt: str, user_prompt: str, model: Any = None) -> EditorAnswer:
    agent = Agent(model or persona_model(EDITOR_MODEL_KEY), output_type=PromptedOutput(output_type),
                  system_prompt=system_prompt,
                  model_settings={"anthropic_effort": "low", "anthropic_cache_instructions": "5m", "max_tokens": 16_000})
    result = await agent.run(user_prompt)
    usage = result.usage
    answered = getattr(result.response, "model_name", None) or ""
    provider = (getattr(result.response, "provider_name", None) or "anthropic").lower()
    key = f"{'deepseek' if 'deepseek' in provider else provider}:{answered}" if answered else EDITOR_MODEL_KEY
    cost = usage_cost(key, {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
                            "cache_read_tokens": usage.cache_read_tokens, "cache_write_tokens": usage.cache_write_tokens})
    report_generation(key.split(":", 1)[1], {"input": int(usage.input_tokens or 0), "output": int(usage.output_tokens or 0),
                                              "cache_read": int(usage.cache_read_tokens or 0),
                                              "cache_write": int(usage.cache_write_tokens or 0)}, cost)
    return EditorAnswer(as_queries(result.output), cost, key)


async def write_global_queries(report_date: date, discovery: list[SourceResult], model: Any = None) -> EditorAnswer:
    prompt = json.dumps({"date": report_date.isoformat(),
                         "discovery": [{"source": s.source_name, "content": s.content or ""} for s in discovery]},
                        ensure_ascii=False)
    return await _ask(GlobalQueries, GLOBAL_EDITOR_PROMPT, prompt, model)


async def write_desk_queries(coin: dict, report_date: date, front_page: str | None, markets: str | None,
                             model: Any = None) -> EditorAnswer:
    prompt = json.dumps({"date": report_date.isoformat(), "coin": coin,
                         "front_page": front_page, "markets": markets}, ensure_ascii=False)
    return await _ask(DeskQueries, DESK_EDITOR_PROMPT, prompt, model)


__all__ = ["DESK_EDITOR_PROMPT", "EDITOR_MODEL_KEY", "GLOBAL_EDITOR_PROMPT", "DeskQueries", "EditorAnswer",
           "GlobalQueries", "Search", "as_queries", "write_desk_queries", "write_global_queries"]
