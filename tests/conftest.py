from __future__ import annotations

import inspect
import logging
import os
import sys
from datetime import date, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.config.settings import settings
from app.infra.db.store import DataStore
from app.infra.llm.anthropic_service import AnthropicService
from app.infra.llm.perplexity_service import PerplexityService
from app.infra.prices.yfinance_provider import YFinanceDataProvider
from app.market.prices.price_agent import PriceAgent
from app.market.sentiment.sentiment_agent import SentimentAgent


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
        # Every source name a run may legitimately report: one per section, plus
        # the fallback leg of each pair. A run reports six of these, which six
        # depending on which primaries answered.
        "allowed_sources": {
            "tavily",
            "tavily_regulatory",
            "openai_web",
            "perplexity_market",
            "perplexity_sonar",
            "tavily_geo",
            "tavily_technical",
            "tavily_social",
            "perplexity_social",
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
    from app.infra.db.repositories import PriceRepository

    return PriceRepository(db_session)


@pytest_asyncio.fixture
async def news_repo(db_session: AsyncSession):
    import pytest as _pytest

    _pytest.skip("news repository removed 2026-08-15 - newspapers are the news source")


@pytest_asyncio.fixture
async def sentiment_repo(db_session: AsyncSession):
    from app.infra.db.repositories import SentimentRepository

    return SentimentRepository(db_session)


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
    # yfinance leads settings.price_provider_order; Binance is geo-blocked from
    # cloud containers and pings on construction, so it never backs a fixture.
    return PriceAgent(service=YFinanceDataProvider(), store=real_store)


@pytest_asyncio.fixture
async def real_llm_agents(real_store: DataStore):
    _require_secret("ANTHROPIC_API_KEY", settings.anthropic_api_key)
    _require_secret("PERPLEXITY_API_KEY", settings.perplexity_api_key)

    openai_service = None  # no daily call is on OpenAI since 2026-10-18
    perplexity_service = PerplexityService()
    sentiment_agent = SentimentAgent(service=AnthropicService(), store=real_store)
    try:
        yield {
            "openai_service": openai_service,
            "perplexity_service": perplexity_service,
            "sentiment_agent": sentiment_agent,
        }
    finally:
        await _safe_close_service_clients(openai_service, perplexity_service)


@pytest_asyncio.fixture
async def real_market_snapshot(
    real_price_agent: PriceAgent,
    real_llm_agents,
    real_store: DataStore,
    integration_end_date: date,
):
    sentiment_agent: SentimentAgent = real_llm_agents["sentiment_agent"]

    prices = await real_price_agent.fetch_and_process(
        days=4,
        symbol="BTCUSDT",
        end_date=integration_end_date,
    )
    # Sentiments come from the DB cache (scored from stored newspapers by the
    # daily flow); this fixture reads whatever the window already holds.
    start = integration_end_date - timedelta(days=3)
    sentiments = await real_store.fetch_sentiments("BTCUSDT", start, integration_end_date)
    news = []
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
    from app.infra.db.session import engine as global_engine

    await global_engine.dispose()


@pytest.fixture(autouse=True)
def _no_langsmith_traces_for_free_tests(request):
    """A bare ``pytest`` must never write traces into the production LangSmith project.

    ``.env`` says ``LANGSMITH_TRACING=true`` and several modules call
    ``load_dotenv(override=True)`` at import, so an env-var guard is not enough;
    the tracing contextvar wins over the environment. Paid/DB tiers keep tracing
    (a real call is worth a trace).
    """
    if request.node.get_closest_marker("free") is None:
        yield
        return
    from langsmith.run_helpers import tracing_context

    with tracing_context(enabled=False):
        yield


@pytest_asyncio.fixture(autouse=True)
async def _close_ai_settings_clients():
    """Close any AsyncOpenAI httpx clients held by AI_SETTINGS,
    preventing segfault on Windows process exit."""
    yield
    from app.config.ai_settings import AI_SETTINGS

    for config_attr in (
        "NEWS_SERVICE_CONFIG",
        "SENTIMENT_SERVICE_CONFIG",
        "NEWSPAPER_WRITER_CONFIG",
    ):
        config = getattr(AI_SETTINGS, config_attr, None)
        if config:
            await _safe_close_service_clients(config.service)


# ---------------------------------------------------------------------------
# Resource / cost tiering
# ---------------------------------------------------------------------------
# Keeps a bare `pytest` free, offline and deterministic. Every collected test is
# auto-classified into exactly one tier (an explicit @pytest.mark.<tier> wins;
# otherwise it is inferred from the file path). Only the `free` tier runs unless
# you opt in:
#
#   pytest                    # free only  — no network, no DB, $0 (default)
#   pytest --run-db           # + real Supabase tests (no money)
#   pytest --run-net          # + free external APIs that need internet
#   pytest --run-cost         # + PAID LLM / scraper / embedding tests (real money)
#   pytest --run-all          # everything
#   pytest -m cost            # select a tier directly (markers are also applied)
#
# To make a non-cost tier run by default, add it to _DEFAULT_ON below.

_DEFAULT_ON = {"free"}

# Filenames that cost real money despite not ending in `_real.py`.
_COST_BASENAMES = {
}
# Non-cost DB tests that live outside db_tests/.
_DB_BASENAMES = {"test_db_logging_output.py"}
# Free external APIs (no money) that still need internet.
_NETWORK_BASENAMES = {
    "test_ccxt_provider.py",
    "test_yfinance_provider.py",
    "test_price_agent_provider.py",
}
# Pure tests that happen to live under a heavier directory (none today).
_FORCE_FREE_BASENAMES: set[str] = set()


def _resource_tier(item) -> str:
    """Classify a test into free|db|network|cost (most-restrictive first)."""
    for tier in ("cost", "db", "network"):
        if item.get_closest_marker(tier) is not None:
            return tier

    path = str(getattr(item, "fspath", "")).replace("\\", "/").lower()
    base = path.rsplit("/", 1)[-1]

    if base in _FORCE_FREE_BASENAMES:
        return "free"
    if base.endswith("_real.py") or "/agent_tests/" in path or base in _COST_BASENAMES:
        return "cost"
    if "/db_tests/" in path or base in _DB_BASENAMES:
        return "db"
    if base in _NETWORK_BASENAMES:
        return "network"
    return "free"


def pytest_addoption(parser):
    group = parser.getgroup("resource tiers")
    group.addoption("--run-cost", action="store_true", default=False,
                    help="run tests that call PAID external APIs (LLM/scrapers/embeddings) - real money")
    group.addoption("--run-db", action="store_true", default=False,
                    help="run tests that need the real Supabase database (no money)")
    group.addoption("--run-net", action="store_true", default=False,
                    help="run tests that call free external APIs but need internet (yfinance/ccxt)")
    group.addoption("--run-all", action="store_true", default=False,
                    help="run every tier (free + db + network + cost)")


def pytest_collection_modifyitems(config, items):
    run_all = config.getoption("--run-all")
    enabled = {
        "free": True,
        "db": run_all or config.getoption("--run-db") or "db" in _DEFAULT_ON,
        "network": run_all or config.getoption("--run-net") or "network" in _DEFAULT_ON,
        "cost": run_all or config.getoption("--run-cost") or "cost" in _DEFAULT_ON,
    }
    skip_reason = {
        "db": "needs --run-db (real Supabase database)",
        "network": "needs --run-net (free external API, internet required)",
        "cost": "needs --run-cost (PAID external API - real money)",
    }
    for item in items:
        tier = _resource_tier(item)
        item.add_marker(getattr(pytest.mark, tier))
        if not enabled[tier]:
            item.add_marker(pytest.mark.skip(reason=skip_reason[tier]))
