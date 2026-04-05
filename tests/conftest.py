from __future__ import annotations
import inspect
import logging
from pathlib import Path
import sys


import os
from datetime import date, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from ai.agents.newspaper_agent import NewspaperAgent
from ai.agents.news_agent import NewsAgent
from ai.agents.price_agent import PriceAgent
from ai.agents.sentiment_agent import SentimentAgent
from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.schemas.crypto.newspaper_response import (
    NewspaperQueries,
    NewspaperResult,
    SourceResult,
)
from ai.services.crypto.newspaper_query_service import NewspaperQueryService
from core.config.settings import settings
from core.llm.enums import OpenAIModelEnums
from infra.db.store import DataStore
from infra.llm.groq_service import GroqService
from infra.llm.openai_service import OpenAIService
from infra.llm.perplexity_service import PerplexityService
from infra.llm.xai_service import XAIService
from infra.services.binance_service import BinanceService
from infra.services.tavily_service import TavilyService


def _require_secret(env_name: str, settings_value: str) -> None:
    if os.getenv(env_name, "").strip():
        return
    if settings_value.strip():
        return
    pytest.skip(f"{env_name} is required for real-data integration test.")


@pytest.fixture
def integration_end_date() -> date:
    return date.today() - timedelta(days=3)


@pytest.fixture
def btcusdt_test_values(integration_end_date: date) -> dict[str, object]:
    return {
        "symbol": "BTCUSDT",
        "asset": "BTC",
        "report_date": integration_end_date.isoformat(),
        "lookback_days": 4,
        "expected_sources": {
            "tavily",
            "groq_compound",
            "openai_web",
            "perplexity_sonar",
            "xai_web",
            "xai_x",
        },
        "expected_categories": {
            "macro_economic",
            "regulatory_political",
            "market_analysis",
            "geopolitical_global",
            "technical_trading",
            "social_pulse",
        },
        "sample_news_text": (
            "Bitcoin traded near key resistance while macro data and ETF flows "
            "remained the dominant drivers for BTCUSDT sentiment."
        ),
    }


@pytest.fixture
def btcusdt_mock_newspaper_result(
    btcusdt_test_values: dict[str, object],
) -> NewspaperResult:
    report_date = date.fromisoformat(str(btcusdt_test_values["report_date"]))
    queries = NewspaperQueries(
        macro_economic="BTC macro setup and Fed liquidity backdrop",
        regulatory_political="BTC regulation and ETF policy headlines",
        market_analysis="BTCUSDT market structure and analyst commentary",
        geopolitical_global="Bitcoin reaction to global geopolitical risk",
        technical_trading="BTCUSDT technical levels and derivatives flow",
        social_pulse="BTC social sentiment and trader positioning",
    )
    source_results = [
        SourceResult(
            source_name="tavily",
            query_category="macro_economic",
            query=queries.macro_economic,
            content="Macro liquidity remained supportive with no major shock event.",
        ),
        SourceResult(
            source_name="groq_compound",
            query_category="regulatory_political",
            query=queries.regulatory_political,
            content="Regulatory tone stayed neutral and ETF flow narrative remained constructive.",
        ),
        SourceResult(
            source_name="openai_web",
            query_category="market_analysis",
            query=queries.market_analysis,
            content="Analysts highlighted consolidation above support with steady spot demand.",
        ),
        SourceResult(
            source_name="perplexity_sonar",
            query_category="geopolitical_global",
            query=queries.geopolitical_global,
            content="Global risk headlines had limited direct spillover into BTC on this session.",
        ),
        SourceResult(
            source_name="xai_web",
            query_category="technical_trading",
            query=queries.technical_trading,
            content="Technical structure remained range-bound with resistance overhead.",
        ),
        SourceResult(
            source_name="xai_x",
            query_category="social_pulse",
            query=queries.social_pulse,
            content="Social chatter stayed constructive but not euphoric.",
        ),
    ]
    return NewspaperResult(
        symbol=str(btcusdt_test_values["symbol"]),
        asset=str(btcusdt_test_values["asset"]),
        report_date=report_date,
        queries=queries,
        source_results=source_results,
        warnings=[],
    )


async def _safe_close(resource) -> None:
    if resource is None:
        return

    for method_name in ("aclose", "close"):
        method = getattr(resource, method_name, None)
        if not callable(method):
            continue
        try:
            result = method()
            if inspect.isawaitable(result):
                await result
        except Exception:
            pass
        return


async def _safe_close_service_clients(*services) -> None:
    for service in services:
        if service is None:
            continue
        await _safe_close(getattr(service, "client", None))
        await _safe_close(getattr(service, "_compound_client_instance", None))
        await _safe_close(getattr(service, "_client", None))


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
    return PriceAgent(service=BinanceService(), store=real_store)


@pytest_asyncio.fixture
async def real_llm_agents(real_store: DataStore):
    _require_secret("OPENAI_API_KEY", settings.openai_api_key)
    _require_secret("PERPLEXITY_API_KEY", settings.perplexity_api_key)

    openai_service = OpenAIService(
        default_model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value
    )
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
        await _safe_close_service_clients(openai_service, perplexity_service)


@pytest_asyncio.fixture
async def real_newspaper_agent():
    _require_secret("OPENAI_API_KEY", settings.openai_api_key)

    query_openai_service = OpenAIService(
        default_model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value
    )
    query_cfg = AI_SETTINGS.NEWSPAPER_QUERY_CONFIG
    query_service = NewspaperQueryService(
        config=LLMModelServiceConfig(
            service=query_openai_service,
            system_prompt=query_cfg.system_prompt,
            model=query_cfg.model,
            max_tokens=query_cfg.max_tokens,
            response_format=query_cfg.response_format,
        )
    )
    tavily_service = TavilyService()
    groq_service = GroqService()
    openai_service = OpenAIService(
        default_model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value
    )
    perplexity_service = PerplexityService()
    xai_service = XAIService()

    agent = NewspaperAgent(
        query_service=query_service,
        tavily_service=tavily_service,
        groq_service=groq_service,
        openai_service=openai_service,
        perplexity_service=perplexity_service,
        xai_service=xai_service,
    )
    try:
        yield agent
    finally:
        await _safe_close_service_clients(
            query_openai_service,
            tavily_service,
            groq_service,
            openai_service,
            perplexity_service,
            xai_service,
        )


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


@pytest.fixture(autouse=True, scope="session")
def _silence_juve_stdout_handler():
    """Remove the juve logger's stdout handler so it doesn't corrupt
    pytest / VS Code test-adapter output parsing.  Log records still
    propagate to pytest's built-in log capture (log_cli / caplog)."""
    juve_logger = logging.getLogger("juve")
    stdout_handlers = [
        h
        for h in juve_logger.handlers
        if isinstance(h, logging.StreamHandler) and h.stream is sys.stdout
    ]
    for h in stdout_handlers:
        juve_logger.removeHandler(h)
    juve_logger.propagate = True
    yield
    # restore after session if needed
    for h in stdout_handlers:
        juve_logger.addHandler(h)
    juve_logger.propagate = False


@pytest_asyncio.fixture(autouse=True)
async def _dispose_global_engine():
    """Dispose the global asyncpg connection pool after each test,
    while the function-scoped event loop is still alive."""
    yield
    from infra.db.session import engine as global_engine

    await global_engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def _close_ai_settings_clients():
    """Close any AsyncOpenAI httpx clients held by AI_SETTINGS,
    preventing segfault on Windows process exit."""
    yield
    from ai.config.ai_settings import AI_SETTINGS

    for config_attr in (
        "NEWS_SERVICE_CONFIG",
        "SENTIMENT_SERVICE_CONFIG",
        "REPORT_WRITER_CONFIG",
        "NEWSPAPER_QUERY_CONFIG",
    ):
        config = getattr(AI_SETTINGS, config_attr, None)
        if config:
            await _safe_close_service_clients(config.service)
