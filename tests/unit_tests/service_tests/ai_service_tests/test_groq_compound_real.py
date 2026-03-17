"""Real-data integration tests for GroqService compound (web search + website visit).

All tests make live API calls to Groq. Tests are skipped gracefully if
GROQ_API_KEY is not set in the environment or .env file.
Run with: pytest tests/unit_tests/service_tests/ai_service_tests/test_groq_compound_real.py -s -v
"""
from __future__ import annotations

import json
import os

import pytest
import pytest_asyncio

from core.config.settings import settings
from core.llm.enums import GroqModelEnums
from infra.llm.groq_service import GroqCompoundResult, GroqService


def _require_env(name: str, settings_value: str | None = None) -> str:
    value = os.getenv(name, "").strip()
    if not value and settings_value:
        value = settings_value.strip()
    if not value:
        pytest.skip(f"{name} is required for real-data API tests.")
    return value


def _safe(text: str, n: int = 300) -> str:
    """Truncate and strip non-ASCII for Windows cp1252 terminal."""
    if len(text) > n:
        text = text[:n] + "..."
    return text.encode("ascii", errors="replace").decode("ascii")


@pytest_asyncio.fixture
async def groq_compound_service() -> GroqService:  # type: ignore
    _require_env("GROQ_API_KEY", settings.groq_api_key)
    service = GroqService()
    try:
        yield service
    finally:
        await service.client.close()
        if service._compound_client_instance is not None:
            await service._compound_client_instance.close()


def test_groq_compound_enum_values():
    """Verify Compound enum values match Groq's model IDs — no network call."""
    assert GroqModelEnums.COMPOUND == "groq/compound"
    assert GroqModelEnums.COMPOUND_MINI == "groq/compound-mini"
    print(f"\nCOMPOUND: {GroqModelEnums.COMPOUND}")
    print(f"COMPOUND_MINI: {GroqModelEnums.COMPOUND_MINI}")


@pytest.mark.asyncio
async def test_groq_compound_web_search_bluetooth_speaker(groq_compound_service: GroqService):
    """Compound model uses web search to find the best Bluetooth speakers in 2026."""
    result = await groq_compound_service.create_compound_completion(
        user_prompt=(
            # "What is the best Bluetooth speaker to buy right now in 2026? "
            # "List the top 3 options with pros and cons for each."
            "Find the news about PAXGUSDT token only for date of the 12 february 2026"
        ),
        model=GroqModelEnums.COMPOUND,
    )

    assert isinstance(result, GroqCompoundResult)
    assert result.content, "Expected non-empty content"
    assert result.reasoning is not None, "Compound model should expose reasoning"
    assert len(result.executed_tools) > 0, "Expected at least one tool call (web search)"

    search_tools = [t for t in result.executed_tools if t.get("type") == "search"]
    assert len(search_tools) > 0, "Expected at least one search tool call"

    usage = groq_compound_service.get_last_usage()
    assert usage is not None

    print(f"\nContent preview: {_safe(result.content)}")
    print(f"Reasoning preview: {_safe(result.reasoning or '')}")
    print(f"Executed tools count: {len(result.executed_tools)}")
    search_results = result.executed_tools[0].get("search_results", {})
    raw_results = search_results.get("results", []) if isinstance(search_results, dict) else []
    print(f"Search results count: {len(raw_results)}")
    if raw_results:
        print(f"First result URL: {_safe(raw_results[0].get('url', ''))}")
    print(f"EXECUTED TOOLS:\n{json.dumps(result.executed_tools, indent=2, ensure_ascii=False)[:2000]}")  # Print first 2000 chars of tools for inspection
    print(f"Usage: {usage}")


@pytest.mark.asyncio
async def test_groq_compound_mini_web_search(groq_compound_service: GroqService):
    """Compound Mini also uses web search to answer Bluetooth speaker query."""
    result: GroqCompoundResult = await groq_compound_service.create_compound_completion(
        user_prompt=(
            "What is the best Bluetooth speaker to buy right now in 2026? "
            "Give me the top 3 picks."
        ),
        model=GroqModelEnums.COMPOUND_MINI,
    )

    assert isinstance(result, GroqCompoundResult)
    assert result.content, "Expected non-empty content"
    assert len(result.executed_tools) > 0, "Expected at least one tool call"

    print(f"\nCompound Mini content: {_safe(result.content)}")
    print(f"Tools fired: {[t.get('type') for t in result.executed_tools]}")
    
    print(json.dumps(result.__dict__, indent=2))  # Print first 1000 chars of tools for inspection


@pytest.mark.asyncio
async def test_groq_compound_search_settings_exclude_domain(groq_compound_service: GroqService):
    """search_settings exclude_domains filters out specified sites from results."""
    result = await groq_compound_service.create_compound_completion(
        user_prompt=(
            "What are the top 3 Bluetooth speakers recommended by reviewers in 2026?"
        ),
        model=GroqModelEnums.COMPOUND_MINI,
        search_settings={"exclude_domains": ["reddit.com"]},
    )

    assert isinstance(result, GroqCompoundResult)
    assert result.content, "Expected non-empty content"

    all_urls: list[str] = []
    for tool in result.executed_tools:
        sr = tool.get("search_results", {})
        if isinstance(sr, dict):
            for r in sr.get("results", []):
                url = r.get("url", "")
                all_urls.append(url)

    reddit_urls = [u for u in all_urls if "reddit.com" in u]
    assert len(reddit_urls) == 0, f"Expected no Reddit URLs, got: {reddit_urls}"

    print(f"\nContent: {_safe(result.content)}")
    print(f"All result URLs: {[_safe(u) for u in all_urls[:5]]}")
    print(f"Reddit URLs found (should be 0): {len(reddit_urls)}")
