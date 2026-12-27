"""Public KZAI citations stay on kzai.org even when Kirke fetches over the internal Docker network.

The fetch address (``KZAI_API_BASE``) and the address a reader opens (``KZAI_PUBLIC_SITE``) are
separate. These tests pin the mapping, the coin and date query, and the rewrite of leftover API URLs.
"""
from __future__ import annotations

from datetime import date

import pytest

from app.config.settings import settings
from app.kzai.client import kzai_url
from app.kzai.public import (citation_block_reason, is_public_citation, kzai_public_url, leaked_addresses,
                             rewrite_api_url)
from app.kzai.sources import kzai_anchor_proof, kzai_day_route, kzai_route

DAY = "2026-11-13"
INTERNAL = "http://kzai-api:8000"

# endpoint, day, symbol, expected public URL
CASES = [
    ("latest", None, None, "https://kzai.org/today"),
    ("latest", None, "ETHUSDT", "https://kzai.org/today?coin=eth"),
    ("latest", None, "STRKUSDT", "https://kzai.org/today?coin=strk"),
    ("day", DAY, None, f"https://kzai.org/today?date={DAY}"),
    ("day", DAY, "ETHUSDT", f"https://kzai.org/today?date={DAY}&coin=eth"),
    ("story", DAY, None, f"https://kzai.org/today?date={DAY}"),
    ("messages", DAY, "STRKUSDT", f"https://kzai.org/today?date={DAY}&coin=strk"),
    ("tool-calls", DAY, None, f"https://kzai.org/today?date={DAY}"),
    ("newspaper", DAY, None, f"https://kzai.org/newspaper?date={DAY}"),
    ("newspaper", DAY, "ETHUSDT", f"https://kzai.org/newspaper?date={DAY}&coin=eth"),
    ("record", None, None, "https://kzai.org/record"),
    ("record", None, "STRKUSDT", "https://kzai.org/record?coin=strk"),
    ("scorecard", None, None, "https://kzai.org/record"),
    ("people", None, "ETHUSDT", "https://kzai.org/population?coin=eth"),
    ("beliefs", None, None, "https://kzai.org/population"),
    ("anchors", None, None, "https://kzai.org/record#sealed"),
    ("anchor-proof", DAY, None, f"https://kzai.org/today?date={DAY}"),
]


@pytest.fixture
def internal_api(monkeypatch):
    monkeypatch.setattr(settings, "kzai_api_base", INTERNAL)
    monkeypatch.setattr(settings, "kzai_public_site", "https://kzai.org")
    return INTERNAL


def test_public_urls_keep_coin_and_date():
    for endpoint, day, symbol, expected in CASES:
        assert kzai_public_url(endpoint, day, symbol) == expected, (endpoint, day, symbol)


def test_fetch_url_follows_the_internal_base_and_citations_do_not(internal_api):
    fetch = kzai_url("day", DAY, "ETHUSDT")
    cite = kzai_public_url("day", DAY, "ETHUSDT")
    assert fetch == f"{INTERNAL}/crowd/days/ETHUSDT/{DAY}"
    assert cite == f"https://kzai.org/today?date={DAY}&coin=eth"
    assert "kzai-api" not in cite and "api.kzai.org" not in cite and "/mcp" not in cite
    for endpoint, day, symbol, expected in CASES:
        public = kzai_public_url(endpoint, day, symbol)
        assert public == expected
        assert public.startswith("https://kzai.org/")
        assert leaked_addresses(public) == []
        if day or endpoint not in ("latest", "record", "scorecard", "people", "beliefs", "anchors"):
            fetched = kzai_url(endpoint, day, symbol)
            assert fetched.startswith(INTERNAL)
            assert rewrite_api_url(fetched) == public


def test_rewrite_maps_internal_and_key_gated_api_addresses(internal_api):
    assert rewrite_api_url(f"{INTERNAL}/crowd/record/BTCUSDT") == "https://kzai.org/record"
    assert rewrite_api_url("https://api.kzai.org/crowd/days/ETHUSDT/2026-12-15") == \
        "https://kzai.org/today?date=2026-12-15&coin=eth"
    assert rewrite_api_url("https://api.kzai.org/newspaper/STRKUSDT/2026-12-15") == \
        "https://kzai.org/newspaper?date=2026-12-15&coin=strk"
    assert rewrite_api_url("https://api.kzai.org/anchors/BTCUSDT/2026-11-14/proof") == \
        "https://kzai.org/today?date=2026-11-14"
    assert rewrite_api_url("https://charts.coinmetrics.io/network-data/") == \
        "https://charts.coinmetrics.io/network-data/"


def test_day_routes_need_a_date():
    with pytest.raises(ValueError):
        kzai_public_url("day")
    with pytest.raises(ValueError):
        kzai_public_url("newspaper")


@pytest.mark.parametrize("url", [
    "http://kzai-api:8000/crowd/record/BTCUSDT",
    "http://localhost:8000/crowd/latest/BTCUSDT",
    "http://127.0.0.1:8000/health",
    "http://10.0.0.8/secret",
    "http://192.168.1.10/x",
    "http://172.16.0.4/x",
    "https://api.kzai.org/crowd/record/BTCUSDT",
    "https://mcp.kzai.org/mcp",
])
def test_internal_and_non_public_hosts_are_blocked(url):
    assert citation_block_reason(url)
    assert not is_public_citation(url)
    assert leaked_addresses(f'<a href="{url}">{url}</a>')


@pytest.mark.parametrize("url", [
    "https://kzai.org/record",
    "https://kzai.org/today?date=2026-11-13&coin=eth",
    "https://papers.kzai.org/kzai-v1-postmortem-v1.0.pdf",
    "https://charts.coinmetrics.io/network-data/",
    "https://kirkeai.org/weekly/6",
])
def test_public_pages_are_allowed(url):
    assert citation_block_reason(url) is None
    assert is_public_citation(url)
    assert leaked_addresses(url) == []


async def test_sources_cite_public_pages_when_the_api_is_internal(internal_api, monkeypatch):
    """Generated citations stay public even when every fetch goes to kzai-api:8000."""
    fetched: list[str] = []

    async def fake_get(endpoint, day=None, *, symbol=None, population=None):
        url = kzai_url(endpoint, day, symbol)
        fetched.append(url)
        if endpoint == "latest":
            raw = {"run": {"verdict": "neutral", "simulation_date": DAY}, "said": {}, "did": {}}
        elif endpoint == "record":
            raw = {"record": {"n_runs": 1}, "equity": {"dates": [DAY]}}
        elif endpoint == "day":
            raw = {"run": {"simulation_date": day, "verdict": "neutral"}, "people": [], "market": {}}
        elif endpoint == "newspaper":
            raw = {"digest": {}, "headlines": {}}
        else:
            raw = {}
        return url, raw

    async def fake_proof(day, *, symbol=None):
        url = kzai_url("anchor-proof", day, symbol)
        fetched.append(url)
        return url, b"\x00OpenTimestamps\x00\x00Proof\x00xxxx"

    monkeypatch.setattr("app.kzai.sources.kzai_get", fake_get)
    monkeypatch.setattr("app.kzai.sources.kzai_proof", fake_proof)
    monkeypatch.setattr("app.kzai.client.kzai_get", fake_get)

    rows = [
        await kzai_route("latest"),
        await kzai_route("record"),
        await kzai_route("people", "ETHUSDT"),
        await kzai_day_route("day", DAY),
        await kzai_day_route("newspaper", DAY, "STRKUSDT"),
        await kzai_anchor_proof(DAY),
    ]
    assert fetched and all(u.startswith(INTERNAL) for u in fetched)
    urls = [row.url for row in rows]
    assert urls == [
        "https://kzai.org/today",
        "https://kzai.org/record",
        "https://kzai.org/population?coin=eth",
        f"https://kzai.org/today?date={DAY}",
        f"https://kzai.org/newspaper?date={DAY}&coin=strk",
        f"https://kzai.org/today?date={DAY}",
    ]
    blob = " ".join(urls)
    assert "kzai-api" not in blob and INTERNAL not in blob
    assert all(is_public_citation(u) for u in urls)
    proof = rows[-1]
    assert proof.data["url"] == proof.url
    assert date.fromisoformat(DAY)
