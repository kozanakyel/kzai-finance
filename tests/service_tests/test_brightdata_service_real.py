"""Real-data tests for BrightDataWebUnlockerClient — no mocks.

All network tests hit the live BrightData Web Unlocker API.
Results are printed so you can inspect the full response structure.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
import pytest
import pytest_asyncio


def _safe(text: str) -> str:
    """Strip non-ASCII characters so print() works on Windows cp1252 consoles."""
    return text.encode("ascii", errors="ignore").decode("ascii")

from core.config.settings import settings
from infra.services.brightdata_service import (
    BRIGHTDATA_WEB_UNLOCKER_CLIENT,
    BrightDataSerpClient,
    BrightDataWebUnlockerClient,
)


def _require_env(name: str, settings_value: str | None = None) -> str:
    value = os.getenv(name, "").strip()
    if not value and settings_value:
        value = settings_value.strip()
    if not value:
        pytest.skip(f"{name} is required for real-data API tests.")
    return value


def _print_response(label: str, result: dict[str, Any]) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {label}")
    print(f"{'=' * 60}")
    for key, value in result.items():
        if key == "body" and isinstance(value, str) and len(value) > 500:
            print(f"  {key}: {value[:500]}... [truncated, total {len(value)} chars]")
        else:
            print(f"  {key}: {value!r}")
    print(f"{'=' * 60}\n")


@pytest_asyncio.fixture
async def bd_client() -> BrightDataWebUnlockerClient:
    _require_env(
        "WEB_UNLOCKER_BRIGHTDATA_API_KEY", settings.web_unlocker_brightdata_api_key
    )
    _require_env("BRIGHTDATA_ZONE", settings.brightdata_zone)
    return BrightDataWebUnlockerClient()


# ---------------------------------------------------------------------------
# Configuration tests (no network call)
# ---------------------------------------------------------------------------


def test_client_loads_credentials_from_settings():
    """Verify client reads api_key, zone, and country from settings."""
    _require_env(
        "WEB_UNLOCKER_BRIGHTDATA_API_KEY", settings.web_unlocker_brightdata_api_key
    )
    _require_env("BRIGHTDATA_ZONE", settings.brightdata_zone)

    client = BrightDataWebUnlockerClient()

    print(
        f"\n[config] api_key={client.api_key!r}  zone={client.zone!r}  country={client.country!r}"
    )

    assert client.api_key, "api_key must not be empty"
    assert client.zone, "zone must not be empty"
    assert client.country == "us"
    assert client.api_key == settings.web_unlocker_brightdata_api_key
    assert client.zone == settings.brightdata_zone


def test_custom_zone_overrides_default():
    """Verify zone parameter overrides the default from settings."""
    _require_env(
        "WEB_UNLOCKER_BRIGHTDATA_API_KEY", settings.web_unlocker_brightdata_api_key
    )

    client = BrightDataWebUnlockerClient(zone="custom_test_zone")

    print(f"\n[config] zone overridden to: {client.zone!r}")

    assert client.zone == "custom_test_zone"


def test_singleton_client_is_configured():
    """Verify the module-level singleton is properly instantiated and configured."""
    _require_env(
        "WEB_UNLOCKER_BRIGHTDATA_API_KEY", settings.web_unlocker_brightdata_api_key
    )
    _require_env("BRIGHTDATA_ZONE", settings.brightdata_zone)

    print(
        f"\n[singleton] zone={BRIGHTDATA_WEB_UNLOCKER_CLIENT.zone!r}"
        f"  country={BRIGHTDATA_WEB_UNLOCKER_CLIENT.country!r}"
        f"  base_url={BRIGHTDATA_WEB_UNLOCKER_CLIENT.BASE_URL!r}"
    )

    assert BRIGHTDATA_WEB_UNLOCKER_CLIENT is not None
    assert BRIGHTDATA_WEB_UNLOCKER_CLIENT.api_key
    assert BRIGHTDATA_WEB_UNLOCKER_CLIENT.zone
    assert (
        BRIGHTDATA_WEB_UNLOCKER_CLIENT.BASE_URL == "https://api.brightdata.com/request"
    )


# ---------------------------------------------------------------------------
# Real network tests — response is JSON with Markdown body
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fetch_example_com_returns_json(bd_client: BrightDataWebUnlockerClient):
    """Fetch example.com and verify the response is a JSON dict."""
    result = await bd_client.fetch("https://www.example.com")

    _print_response("test_fetch_example_com_returns_json", result)

    assert isinstance(result, dict), "Response must be a dict (format=json)"


@pytest.mark.asyncio
async def test_fetch_response_contains_body(bd_client: BrightDataWebUnlockerClient):
    """Verify the JSON response includes a non-empty 'body' key with Markdown content."""
    result = await bd_client.fetch("https://www.example.com")

    _print_response("test_fetch_response_contains_body", result)

    assert (
        "body" in result
    ), f"Expected 'body' key in response, got keys: {list(result.keys())}"
    assert isinstance(result["body"], str)
    assert len(result["body"]) > 0, "body must not be empty"


@pytest.mark.asyncio
async def test_fetch_body_is_markdown(bd_client: BrightDataWebUnlockerClient):
    """Verify the body field looks like Markdown (not raw HTML)."""
    result = await bd_client.fetch("https://www.example.com")

    body: str = result.get("body", "")

    print(f"\n[markdown body preview]\n{_safe(body[:800])}")

    assert "<html" not in body.lower(), "body should be Markdown, not raw HTML"
    assert len(body) > 0


@pytest.mark.asyncio
async def test_fetch_httpbin_returns_json(bd_client: BrightDataWebUnlockerClient):
    """Fetch httpbin HTML page and verify JSON envelope is returned."""
    result = await bd_client.fetch("https://httpbin.org/html")

    _print_response("test_fetch_httpbin_returns_json", result)

    assert isinstance(result, dict)
    assert "body" in result
    assert len(result["body"]) > 100


@pytest.mark.asyncio
async def test_fetch_multiple_urls_sequentially(bd_client: BrightDataWebUnlockerClient):
    """Fetch two different URLs sequentially and verify both return valid JSON."""
    urls = [
        "https://www.example.com",
        "https://httpbin.org/html",
    ]
    for url in urls:
        result = await bd_client.fetch(url)
        print(
            f"\n[multi-fetch] url={url!r}  keys={list(result.keys())}  body_len={len(result.get('body', ''))}"
        )
        assert isinstance(result, dict), f"Expected dict for {url}"
        assert "body" in result


# ---------------------------------------------------------------------------
# format=raw vs format=json+markdown comparison — MarketWatch
# ---------------------------------------------------------------------------

TARGET_URL = "https://www.marketwatch.com/"


@pytest.mark.asyncio
async def test_compare_raw_vs_json_markdown_marketwatch(
    bd_client: BrightDataWebUnlockerClient,
):
    """Fetch MarketWatch with both format=raw and format=json+data_format=markdown.

    Prints a side-by-side comparison so you can decide which is better for LLM use.
    """
    raw_html: str = await bd_client.fetch_raw(TARGET_URL)
    json_result: dict[str, Any] = await bd_client.fetch(TARGET_URL)
    markdown_body: str = json_result.get("body", "")

    # ---- sizes ----
    raw_size = len(raw_html)
    md_size = len(markdown_body)
    reduction_pct = round((1 - md_size / raw_size) * 100, 1) if raw_size else 0

    print("\n" + "=" * 70)
    print("  FORMAT COMPARISON: MarketWatch")
    print("=" * 70)

    print(f"\n{'-' * 70}")
    print("  [RAW HTML]")
    print(f"  total chars : {raw_size:,}")
    print(
        f"  contains <script> tags: {'yes' if '<script' in raw_html.lower() else 'no'}"
    )
    print(
        f"  contains <style> tags : {'yes' if '<style' in raw_html.lower() else 'no'}"
    )
    print(f"\n  --- first 800 chars ---\n{_safe(raw_html[:800])}")

    print(f"\n{'-' * 70}")
    print("  [JSON + MARKDOWN]")
    print(f"  status_code : {json_result.get('status_code')}")
    print(f"  total chars : {md_size:,}")
    print(f"  size reduction vs raw: {reduction_pct}%")
    print(
        f"  contains <script> tags: {'yes' if '<script' in markdown_body.lower() else 'no'}"
    )
    print(
        f"  contains <html> tags  : {'yes' if '<html' in markdown_body.lower() else 'no'}"
    )
    print(f"\n  --- first 800 chars ---\n{_safe(markdown_body[:800])}")

    print(f"\n{'-' * 70}")
    print("  VERDICT METRICS (for LLM use)")
    print(f"  Raw HTML size    : {raw_size:>10,} chars")
    print(f"  Markdown size    : {md_size:>10,} chars")
    print(f"  Token savings ~  : {reduction_pct}% fewer chars - fewer tokens")
    print(
        f"  Markdown is clean: {'yes - no HTML noise' if '<html' not in markdown_body.lower() else 'no'}"
    )
    print("=" * 70 + "\n")

    # basic correctness assertions
    assert raw_size > 0, "raw HTML must not be empty"
    assert md_size > 0, "markdown body must not be empty"
    assert (
        "<html" not in markdown_body.lower()
    ), "markdown body should not contain raw HTML tags"
    assert json_result.get("status_code") == 200

    print(f"all raw results: {_safe(str(json_result)[:300])}... [truncated]")


@pytest.mark.asyncio
async def test_fetch_raises_on_invalid_api_key():
    """Client with a wrong API key should raise httpx.HTTPStatusError."""
    _require_env("BRIGHTDATA_ZONE", settings.brightdata_zone)

    bad_client = BrightDataWebUnlockerClient.__new__(BrightDataWebUnlockerClient)
    bad_client.api_key = "invalid-key-000000"
    bad_client.zone = settings.brightdata_zone
    bad_client.country = "us"

    print(
        "\n[error test] Sending request with invalid API key - expect HTTPStatusError"
    )

    with pytest.raises(httpx.HTTPStatusError) as exc_info:
        await bad_client.fetch("https://www.example.com")

    print(f"[error test] Got expected error: {exc_info.value}")


# ---------------------------------------------------------------------------
# SERP API tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_serp_search_returns_results():
    """Search for a keyword via SERP zone and verify raw HTML response."""
    _require_env(
        "WEB_UNLOCKER_BRIGHTDATA_API_KEY", settings.web_unlocker_brightdata_api_key
    )
    _require_env("BRIGHTDATA_SERP_ZONE", settings.brightdata_serp_zone)

    client = BrightDataSerpClient()
    result = await client.search("youtube url for weekly bitcoin analysis")

    print(
        f"\n[serp] type={type(result).__name__}  keys={list(result.keys()) if isinstance(result, dict) else 'n/a'}"
    )
    print(f"[serp] preview={str(result)!r}")

    assert isinstance(result, dict), "Response must be a dict"
    assert len(result) > 0, "response must not be empty"
