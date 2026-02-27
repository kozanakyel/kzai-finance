from __future__ import annotations
from pathlib import Path
import sys


import os
from datetime import date, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from ai.agents.news_agent import NewsAgent
from ai.agents.price_agent import PriceAgent
from ai.agents.sentiment_agent import SentimentAgent
from core.config.settings import settings
from core.llm.enums import OpenAIModelEnums
from infra.db.store import DataStore
from infra.llm.openai_service import OpenAIService
from infra.llm.perplexity_service import PerplexityService
from infra.services.binance_service import BinanceService


def _require_secret(env_name: str, settings_value: str) -> None:
    if os.getenv(env_name, "").strip():
        return
    if settings_value.strip():
        return
    pytest.skip(f"{env_name} is required for real-data integration test.")


@pytest.fixture
def integration_end_date() -> date:
    return date.today() - timedelta(days=3)


# ---------------------------------------------------------------------------
# Per-test NullPool session and per-repo fixtures (example pattern)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db_session():
    """Per-test async session with NullPool (no asyncpg event-loop reuse).

    Rolls back after each test so data is never persisted.
    Skips gracefully when the database is not reachable.
    """
    try:
        engine = create_async_engine(
            settings.database_url, poolclass=NullPool, echo=False
        )
        async with AsyncSession(engine, expire_on_commit=False) as session:
            yield session
            await session.rollback()
        await engine.dispose()
    except Exception as exc:
        pytest.skip(f"Database unavailable for session fixture: {exc}")


@pytest_asyncio.fixture
async def price_repo(db_session: AsyncSession):
    from infra.db.repositories import PriceRepository
    return PriceRepository(db_session)


@pytest_asyncio.fixture
async def news_repo(db_session: AsyncSession):
    from infra.db.repositories import NewsRepository
    return NewsRepository(db_session)


@pytest_asyncio.fixture
async def sentiment_repo(db_session: AsyncSession):
    from infra.db.repositories import SentimentRepository
    return SentimentRepository(db_session)


@pytest_asyncio.fixture
async def vector_repo(db_session: AsyncSession):
    from infra.db.vector_repository import VectorStoreRepository
    return VectorStoreRepository(db_session)


# ---------------------------------------------------------------------------
# Legacy DataStore-based fixtures (kept for backward compat)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def real_store() -> DataStore:
    store = DataStore()
    try:
        await store.initialize()
    except Exception as exc:
        pytest.skip(f"Database unavailable for real-data integration test: {exc}")
    return store


@pytest_asyncio.fixture
async def real_price_agent(real_store: DataStore) -> PriceAgent:
    return PriceAgent(service=BinanceService(disable_proxy=True), store=real_store)


@pytest_asyncio.fixture
async def real_llm_agents(real_store: DataStore):
    _require_secret("OPENAI_API_KEY", settings.openai_api_key)
    _require_secret("PERPLEXITY_API_KEY", settings.perplexity_api_key)

    openai_service = OpenAIService(default_model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value)
    perplexity_service = PerplexityService()
    news_agent = NewsAgent(perplexity_service=perplexity_service, store=real_store)
    sentiment_agent = SentimentAgent(service=openai_service, store=real_store)
    try:
        yield {
            "openai_service": openai_service,
            "perplexity_service": perplexity_service,
            "news_agent": news_agent,
            "sentiment_agent": sentiment_agent,
        }
    finally:
        await openai_service.client.close()
        await perplexity_service.client.close()


@pytest_asyncio.fixture
async def real_market_snapshot(
    real_price_agent: PriceAgent,
    real_llm_agents,
    integration_end_date: date,
):
    news_agent: NewsAgent = real_llm_agents["news_agent"]
    sentiment_agent: SentimentAgent = real_llm_agents["sentiment_agent"]

    prices = await real_price_agent.fetch_and_process(
        days=4,
        symbol="BTCUSDT",
        end_date=integration_end_date,
    )
    news = await news_agent.fetch_news_range(
        end_date=integration_end_date,
        days=4,
        asset="BTC",
        symbol="BTCUSDT",
    )
    sentiments = await sentiment_agent.analyze_all(news, symbol="BTCUSDT")
    return {
        "prices": prices,
        "news": news,
        "sentiments": sentiments,
        "end_date": integration_end_date,
    }
