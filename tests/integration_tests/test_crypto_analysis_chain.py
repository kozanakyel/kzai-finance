"""Integration tests for CryptoAnalysisChain — one test per pipeline step.

Each test prints/logs its results so the pipeline output can be
evaluated visually during development.  Uses BTCUSDT with real data.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta

import pytest

from ai.chains.crypto_analysis_chain import CryptoAnalysisChain
from core.domain.entities import (
    DailyPrice,
    DailySentiment,
    NewsItem,
)

logger = logging.getLogger(__name__)

SYMBOL = "BTCUSDT"
DAYS = 4


@pytest.fixture
def chain_end_date() -> date:
    return date.today() - timedelta(days=3)


@pytest.fixture
def chain(real_store, chain_end_date) -> CryptoAnalysisChain:
    return CryptoAnalysisChain(
        symbol=SYMBOL,
        days=DAYS,
        end_date=chain_end_date,
        store=real_store,
    )


# ── Step 1: Prices ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_fetch_prices(chain: CryptoAnalysisChain):
    prices = await chain.fetch_prices()

    assert prices, "Expected at least one DailyPrice record"
    assert all(isinstance(p, DailyPrice) for p in prices)

    logger.info("--- fetch_prices results (%d rows) ---", len(prices))
    for p in prices:
        logger.info(
            "  %s  close=%.2f  vol=%.0f  chg=%.2f%%  b/s=%.3f",
            p.date, p.close, p.volume, p.price_change_pct, p.buy_sell_ratio,
        )
    print(f"\n[fetch_prices] Returned {len(prices)} DailyPrice records for {SYMBOL}")


# ── Step 2: News ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_fetch_news(chain: CryptoAnalysisChain, real_llm_agents):
    # Pre-seed the chain with the LLM-backed news agent's store
    news = await chain.fetch_news()

    assert news, "Expected at least one NewsItem"
    assert all(isinstance(n, NewsItem) for n in news)

    logger.info("--- fetch_news results (%d items) ---", len(news))
    for n in news:
        snippet = n.content[:120].replace("\n", " ")
        logger.info("  %s  %s…", n.date, snippet)
    print(f"\n[fetch_news] Returned {len(news)} NewsItem records for {SYMBOL}")


# ── Step 3: Sentiments ────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_analyze_sentiments(chain: CryptoAnalysisChain, real_llm_agents):
    # Steps 2 → 3 depend on news being populated first
    await chain.fetch_news()
    sentiments = await chain.analyze_sentiments()

    assert sentiments, "Expected at least one DailySentiment"
    assert all(isinstance(s, DailySentiment) for s in sentiments)

    logger.info("--- analyze_sentiments results (%d items) ---", len(sentiments))
    for s in sentiments:
        logger.info(
            "  %s  pol=%.2f fed=%.2f trd=%.2f btc=%.2f all=%.2f",
            s.date,
            s.politics_sentiment,
            s.fed_sentiment,
            s.trader_sentiment,
            s.bitcoin_sentiment,
            s.overall_sentiment,
        )
    print(f"\n[analyze_sentiments] Returned {len(sentiments)} DailySentiment records")


# ── Step 4: Features ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_run_full_chain(chain: CryptoAnalysisChain, real_llm_agents):
    result = await chain.run()

    assert result["prices"], "prices should not be empty"
    assert result["news"], "news should not be empty"
    assert result["sentiments"], "sentiments should not be empty"

    logger.info("--- run() full chain summary ---")
    logger.info("  prices     : %d", len(result["prices"]))
    logger.info("  news       : %d", len(result["news"]))
    logger.info("  sentiments : %d", len(result["sentiments"]))
    if result["warnings"]:
        for w in result["warnings"]:
            logger.info("  warning    : %s", w)

    print(f"\n[run] Full chain completed — "
          f"{len(result['prices'])} prices, "
          f"{len(result['news'])} news, "
          f"{len(result['sentiments'])} sentiments")
