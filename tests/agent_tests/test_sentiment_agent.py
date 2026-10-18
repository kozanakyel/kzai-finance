"""Real-data integration tests for SentimentLLMService and SentimentAgent.

Test plan:
1. test_sentiment_llm_service_direct
   — Call SentimentLLMService.execute() directly with a hand-crafted BTC
     news text: bypasses DB and SentimentAgent entirely. Good for verifying
     that the LLM + prompt produce valid JSON scores.

2. test_sentiment_agent_analyze_one
   — Call SentimentAgent._analyze_one() with a real NewsItem fetched live
     from the news LLM. No DB write, pure LLM call path.

3. test_sentiment_agent_analyze_all_aggregate
   — Call SentimentAgent.analyze_all() with a real list of NewsItems for
     BTCUSDT (2 days).  Results are written to DB on first run (cache-miss)
     and read from cache on second run (cache-hit).  Prints the full
     sentiment table for visual evaluation.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import date, timedelta

import pytest

from ai.agents.sentiment_agent import SentimentAgent
from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.schemas.crypto.sentiment_response import SentimentResponse
from ai.services.crypto.sentiment_llm_service import SentimentLLMService
from core.domain.entities import DailySentiment, NewsItem

logger = logging.getLogger(__name__)


def _require_openai():
    from core.config.settings import settings

    if not (os.getenv("OPENAI_API_KEY", "").strip() or settings.openai_api_key.strip()):
        pytest.skip("OPENAI_API_KEY required for real SentimentLLMService test.")


# ── 1. SentimentLLMService — direct call, no DB, no agent ───────────────────


@pytest.mark.asyncio
async def test_sentiment_llm_service_direct(real_llm_agents):
    """Call SentimentLLMService.execute() directly with BTC news text.

    Validates that the LLM prompt returns parseable JSON with all expected
    score fields in the [-1.0, 1.0] range.
    """
    _require_openai()

    live_openai = real_llm_agents["openai_service"]
    cfg = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
    svc = SentimentLLMService(
        config=LLMModelServiceConfig(
            service=live_openai,
            system_prompt=cfg.system_prompt,
            model=cfg.model,
            max_tokens=cfg.max_tokens,
            response_format=cfg.response_format,
        )
    )
    news_text = """
        INTELLIGENCE BRIEF — BTC/USD **Reference Date: March 21, 2026**  ---  MACRO | No material catalyst today — Impact: LOW — Price implication: Neutral. Macroeconomic backdrop remains supportive; central banks providing clearer interest rate guidance for 2026 remainder, positioning BTC as hedge 

[NewsLLMService BTC] date=2026-03-21  chars=2093
  # DAILY INTELLIGENCE BRIEF — BTC/USD
**Reference Date: March 21, 2026**

---

MACRO | No material catalyst today — Impact: LOW — Price implication: Neutral. Macroeconomic backdrop remains supportive; central banks providing clearer interest rate guidance for 2026 remainder, positioning BTC as hedge against currency fluctuation. USD relative stability maintaining predictable trading range.[4]

REGULATORY | Spot ETF inflows sustaining institutional demand — Impact: MED — Price implication: Mildly constructive. Consistent institutional ETF inflows cited as primary driver of BTC resilience above $70,000 support; no adverse regulatory developments reported.[4]

INSTITUTIONAL | Spot ETF flows supporting consolidation above $70k — Impact: MED — Price implication: Bullish structural support. Institutional inflows attributed to "generally optimistic outlook across broader digital asset sector"; robust trading activity during early morning hours maintained steady market valuation.[4]

ON-CHAIN | No material whale activity or exchange flow data reported — Impact: LOW — Price implication: Neutral. Insufficient on-chain intelligence in available data stream for directional assessment.

TECHNICAL | BTC consolidating $69,000–$71,500 range; key resistance at $70,800–$71,500 — Impact: HIGH — Price implication: Bearish structure risk. BTC trading $70,722.62 as of March 21, 8:22 AM IST, maintaining position above $70,000 critical support but below 20-day EMA ($70,515) and 50-day EMA ($72,568).[4][5] RSI below 50 signals weakening bearish momentum.[7] Bull Flag formation identified on daily chart with $67,500 support and $72,000–$72,500 upper boundary; break below $65,800 risks retest toward $63,000–$65,000 zone.[5] Fibonacci retracement at $70,800 acting as immediate overhead resistance.[7] Elliott Wave analysis suggests sideways consolidation followed by probable bearish double-zigzag completion; decisive breakout above $73,416.82 required to confirm bullish continuation.[3] Prediction markets pricing $68,900+ at 98¢ probability, indicating modest downside risk priced in.[1]"""

    result = await svc.execute(
        prompt=json.dumps({"asset": "BTC", "symbol": "BTCUSDT", "news_text": news_text}, ensure_ascii=False)
    )

    assert isinstance(result, SentimentResponse)
    for field in (
        "politics_score",
        "fed_score",
        "trader_score",
        "bitcoin_score",
        "overall_score",
    ):
        value = getattr(result, field)
        assert -1.0 <= value <= 1.0, f"{field}={value} out of range"

    logger.info("--- SentimentLLMService.execute() direct result ---")
    logger.info("  politics : %+.4f", result.politics_score)
    logger.info("  fed      : %+.4f", result.fed_score)
    logger.info("  trader   : %+.4f", result.trader_score)
    logger.info("  bitcoin  : %+.4f", result.bitcoin_score)
    logger.info("  overall  : %+.4f", result.overall_score)
    logger.info("  explain  : %s", result.explanation[:200])

    print(f"\n[SentimentLLMService direct]")
    print(
        f"  politics={result.politics_score:+.4f}  fed={result.fed_score:+.4f}  "
        f"trader={result.trader_score:+.4f}  btc={result.bitcoin_score:+.4f}  "
        f"overall={result.overall_score:+.4f}"
    )
    print(f"  explanation: {result.explanation}")


# ── 2. SentimentAgent._analyze_one — single NewsItem from live news LLM ──────

