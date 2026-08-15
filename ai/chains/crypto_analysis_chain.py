"""Class-based async chain for the full crypto analysis pipeline.

This chain composes agents + ML steps into a single callable for the
30-day BTCUSDT real-run scenario. DB writes happen only after all LLM
calls are complete (template rule: never hold DB session during LLM calls).
"""

from __future__ import annotations

from datetime import date

from langsmith import traceable

from ai.agents.news_agent import NewsAgent
from ai.agents.price_agent import PriceAgent
from ai.agents.sentiment_agent import SentimentAgent
from core.domain.entities import (
    DailyPrice,
    DailySentiment,
    NewsItem,
)
from core.domain.repositories import IDataStore
from infra.libs.logger import get_logger
from utils.symbols import symbol_to_asset

logger = get_logger("ai.chains.crypto_analysis")


class CryptoAnalysisChain:
    """OOP pipeline: prices → news → sentiment.

    Each pipeline step is an independent method, making the chain easy
    to test and extend without touching the overall orchestration. The
    XGBoost feature/prediction steps were removed 2026-08-15 (see
    docs/notes/2026-08-14-reality-audit.md).
    """

    def __init__(
        self,
        symbol: str,
        days: int,
        end_date: date,
        store: IDataStore,
    ) -> None:
        self.symbol = symbol
        self.days = days
        self.end_date = end_date
        self.store = store

        self.warnings: list[str] = []
        self.prices: list[DailyPrice] = []
        self.news: list[NewsItem] = []
        self.sentiments: list[DailySentiment] = []

    # ------------------------------------------------------------------
    # Individual pipeline steps
    # ------------------------------------------------------------------

    async def fetch_prices(self) -> list[DailyPrice]:
        """Step 1: Fetch prices from Binance (cached in DB)."""
        price_agent = PriceAgent(store=self.store)
        self.prices = await price_agent.fetch_and_process(
            days=self.days,
            symbol=self.symbol,
            end_date=self.end_date,
        )
        logger.info({"message": "prices_fetched", "count": len(self.prices)})
        return self.prices

    async def fetch_news(self) -> list[NewsItem]:
        """Step 2: Fetch news from Perplexity (cached in DB)."""
        asset = symbol_to_asset(self.symbol)
        news_agent = NewsAgent(store=self.store)
        self.news = await news_agent.fetch_news_range(
            end_date=self.end_date,
            days=self.days,
            asset=asset,
            symbol=self.symbol,
        )
        logger.info({"message": "news_fetched", "count": len(self.news)})
        return self.news

    async def analyze_sentiments(self) -> list[DailySentiment]:
        """Step 3: Analyze sentiments via OpenAI (cached in DB)."""
        sentiment_agent = SentimentAgent(store=self.store)
        self.sentiments = await sentiment_agent.analyze_all(
            self.news,
            symbol=self.symbol,
        )
        logger.info({"message": "sentiments_analyzed", "count": len(self.sentiments)})
        return self.sentiments

    # ------------------------------------------------------------------
    # Full orchestration
    # ------------------------------------------------------------------

    @traceable(
        run_type="chain",
        name="crypto_analysis_chain",
        tags=["crypto_analysis_chain_runner"],
        metadata={"version": "1.0"},
    )
    async def run(self) -> dict:
        """Execute the full pipeline and return the aggregated result dict."""
        logger.info(
            {
                "message": "chain_start",
                "symbol": self.symbol,
                "days": self.days,
                "end_date": str(self.end_date),
            }
        )

        await self.fetch_prices()
        await self.fetch_news()
        await self.analyze_sentiments()

        return {
            "prices": self.prices,
            "news": self.news,
            "sentiments": self.sentiments,
            "warnings": self.warnings,
        }


# ------------------------------------------------------------------
# Backward-compatible free function
# ------------------------------------------------------------------


async def run_crypto_analysis_chain(
    symbol: str,
    days: int,
    end_date: date,
    store: IDataStore,
) -> dict:
    """Thin wrapper kept for backward compatibility with existing callers."""
    chain = CryptoAnalysisChain(
        symbol=symbol, days=days, end_date=end_date, store=store
    )
    return await chain.run()
