"""Live health check for every PAID external API — cheapest possible call each.

Purpose: answer "which provider is dead right now, and why?" (no key / bad key /
credit exhausted / rate limited / network) without running the real pipeline.

Every probe is deliberately the cheapest request the provider offers:
  - LLMs   : smallest model, ~1 token prompt, tiny max_tokens
  - Tavily : search_depth="basic", max_results=1  (1 credit)
  - BrightData : one request against example.com (a few KB)
  - OpenAI vector store : list-only (no storage, no query cost)
  - Binance : 2 klines (free tier, key only proves auth)

Run:
    venv/Scripts/python.exe -m pytest tests/agent_tests/test_paid_api_health.py --run-cost

    # single provider
    venv/Scripts/python.exe -m pytest tests/agent_tests/test_paid_api_health.py --run-cost -k groq

    # include the slow/expensive BrightData YouTube dataset probe
    HEALTH_CHECK_YOUTUBE=1 venv/Scripts/python.exe -m pytest ... --run-cost

Statuses printed in the summary table:
    OK       provider answered
    NO_KEY   credential missing in .env / settings  (probe skipped)
    AUTH     key present but rejected (401/403/invalid_api_key)
    QUOTA    out of credit / billing / rate limited (402/429/insufficient_quota)
    TIMEOUT  no answer within the probe budget
    ERROR    anything else (message is printed)
"""

from __future__ import annotations

import asyncio
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import pytest

from core.config.settings import settings
from core.llm.enums import (
    GroqModelEnums,
    OpenAIModelEnums,
    PerplexityModelEnums,
    XAIModelEnums,
)

from ..conftest import _safe_close_service_clients

pytestmark = pytest.mark.cost

# Every probe must finish within this budget or it is reported as TIMEOUT.
PROBE_TIMEOUT_S = 60.0

# Shared minimal prompt for all chat-completion probes.
_PING_SYSTEM = "Reply with the single word OK."
_PING_USER = "ping"
_PING_MAX_TOKENS = 16


def _reply_evidence(model: str, text: str) -> str:
    """Describe a chat reply. Reasoning models can burn the whole token budget
    on hidden reasoning and return "" - that still proves the API is alive."""
    if not (text or "").strip():
        return f"model={model} reply=<empty: reasoning consumed the {_PING_MAX_TOKENS}-token budget>"
    return f"model={model} reply={_safe(text, 40)!r}"


def _safe(text: str, n: int = 200) -> str:
    """Truncate and strip non-ASCII (Windows terminal rule)."""
    text = str(text)
    if len(text) > n:
        text = text[:n] + "..."
    return text.encode("ascii", errors="replace").decode("ascii")


# ── Failure classification ────────────────────────────────────────────────────


def _classify(exc: BaseException) -> str:
    """Map an exception onto a coarse status the operator can act on."""
    if isinstance(exc, asyncio.TimeoutError):
        return "TIMEOUT"

    status = getattr(exc, "status_code", None)
    response = getattr(exc, "response", None)
    if status is None and response is not None:
        status = getattr(response, "status_code", None)

    if status in (401, 403):
        return "AUTH"
    if status in (402, 429):
        return "QUOTA"

    text = f"{type(exc).__name__}: {exc}".lower()
    if any(
        token in text
        for token in (
            "insufficient_quota",
            "insufficient credit",
            "insufficient funds",
            "exceeded your current quota",
            "billing",
            "payment required",
            "out of credit",
            "no credits",
            "credit balance",
            "rate limit",
            "too many requests",
            "429",
        )
    ):
        return "QUOTA"
    if any(
        token in text
        for token in (
            "invalid_api_key",
            "invalid api key",
            "incorrect api key",
            "unauthorized",
            "authentication",
            "forbidden",
            "401",
            "403",
        )
    ):
        return "AUTH"
    if "timeout" in text or "timed out" in text:
        return "TIMEOUT"
    return "ERROR"


@dataclass
class ProbeReport:
    name: str
    status: str
    latency_s: float = 0.0
    evidence: str = ""
    error: str = ""


# Filled by each parametrized test, printed once at module teardown.
_REPORTS: list[ProbeReport] = []


# ── Probes: each returns a short human-readable evidence string ──────────────


async def _probe_openai() -> str:
    from infra.llm.openai_service import OpenAIService

    service = OpenAIService(default_model=OpenAIModelEnums.GPT_5_NANO_ALIAS.value)
    try:
        text = await service.create_chat_completion(
            system_prompt=_PING_SYSTEM,
            user_prompt=_PING_USER,
            model=OpenAIModelEnums.GPT_5_NANO_ALIAS.value,
            max_tokens=_PING_MAX_TOKENS,
        )
        return _reply_evidence(OpenAIModelEnums.GPT_5_NANO_ALIAS.value, text)
    finally:
        await _safe_close_service_clients(service)


async def _probe_openai_vector_store() -> str:
    from infra.llm.openai_vector_store_service import OpenAIVectorStoreService

    service = OpenAIVectorStoreService()
    try:
        stores = await service.list_vector_stores(limit=1)
        return f"list_vector_stores ok, visible={len(stores)}"
    finally:
        await _safe_close_service_clients(service)


async def _probe_perplexity() -> str:
    from infra.llm.perplexity_service import PerplexityService

    service = PerplexityService()
    try:
        text = await service.create_chat_completion(
            system_prompt=_PING_SYSTEM,
            user_prompt=_PING_USER,
            model=PerplexityModelEnums.SONAR,
            max_tokens=_PING_MAX_TOKENS,
        )
        return _reply_evidence(PerplexityModelEnums.SONAR, text)
    finally:
        await _safe_close_service_clients(service)


async def _probe_groq() -> str:
    from infra.llm.groq_service import GroqService

    service = GroqService()
    try:
        text = await service.create_chat_completion(
            system_prompt=_PING_SYSTEM,
            user_prompt=_PING_USER,
            model=GroqModelEnums.LLAMA_3_1_8B,
            max_tokens=_PING_MAX_TOKENS,
        )
        return _reply_evidence(GroqModelEnums.LLAMA_3_1_8B, text)
    finally:
        await _safe_close_service_clients(service)


async def _probe_xai() -> str:
    from infra.llm.xai_service import XAIService

    service = XAIService()
    try:
        text = await service.create_chat_completion(
            system_prompt=_PING_SYSTEM,
            user_prompt=_PING_USER,
            model=XAIModelEnums.GROK_4_1_FAST_NON_REASONING,
            max_tokens=_PING_MAX_TOKENS,
        )
        return _reply_evidence(XAIModelEnums.GROK_4_1_FAST_NON_REASONING, text)
    finally:
        await _safe_close_service_clients(service)


async def _probe_tavily() -> str:
    from infra.services.tavily_service import TavilyService

    service = TavilyService()
    try:
        result = await service.search(
            query="bitcoin",
            search_depth="basic",
            max_results=1,
            include_answer=False,
            include_raw_content=False,
            include_images=False,
        )
        results = getattr(result, "results", []) or []
        return f"depth=basic max_results=1 hits={len(results)}"
    finally:
        await _safe_close_service_clients(service)


async def _probe_brightdata_unlocker() -> str:
    from infra.services.brightdata_service import BrightDataWebUnlockerClient

    client = BrightDataWebUnlockerClient()
    payload = await client.fetch("https://example.com")
    body = str(payload.get("body", ""))
    return f"zone={client.zone or '<unset>'} status={payload.get('status_code')} body_chars={len(body)}"


async def _probe_brightdata_serp() -> str:
    from infra.services.brightdata_service import BrightDataSerpClient

    client = BrightDataSerpClient()
    payload = await client.search("bitcoin")
    body = str(payload.get("body", ""))
    return f"zone={client.zone or '<unset>'} status={payload.get('status_code')} body_chars={len(body)}"


async def _probe_brightdata_youtube() -> str:
    from infra.services.brightdata_youtube_service import BrightDataYouTubeService

    service = BrightDataYouTubeService()
    result = await service.get_transcript(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        language="English",
    )
    return f"has_transcript={getattr(result, 'has_transcript', None)}"


async def _probe_binance() -> str:
    from infra.services.binance_service import BinanceService

    service = BinanceService()
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=3)
    klines = await asyncio.to_thread(
        service.get_historical_klines,
        "BTCUSDT",
        "1h",
        start.strftime("%d %b %Y %H:%M:%S"),
        end.strftime("%d %b %Y %H:%M:%S"),
    )
    return f"klines={len(klines)}"


# ── Probe registry ────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Probe:
    name: str
    env_var: str
    key_value: str
    run: object
    note: str = ""
    opt_in_env: str = ""
    extra_required: dict[str, str] = field(default_factory=dict)
    timeout_s: float = PROBE_TIMEOUT_S


PROBES: list[Probe] = [
    Probe("openai", "OPENAI_API_KEY", settings.openai_api_key, _probe_openai,
          "gpt-5-nano, 16 max tokens"),
    Probe("openai_vector_store", "OPENAI_API_KEY", settings.openai_api_key,
          _probe_openai_vector_store, "list only, no storage cost"),
    Probe("perplexity", "PERPLEXITY_API_KEY", settings.perplexity_api_key,
          _probe_perplexity, "sonar, 16 max tokens"),
    Probe("groq", "GROQ_API_KEY", settings.groq_api_key, _probe_groq,
          "llama-3.1-8b-instant, 16 max tokens"),
    Probe("xai", "XAI_API_KEY", settings.xai_api_key, _probe_xai,
          "grok-4-1-fast-non-reasoning, 16 max tokens"),
    Probe("tavily", "TAVILY_API_KEY", settings.tavily_api_key, _probe_tavily,
          "1 search credit"),
    Probe("brightdata_unlocker", "WEB_UNLOCKER_BRIGHTDATA_API_KEY",
          settings.web_unlocker_brightdata_api_key, _probe_brightdata_unlocker,
          "example.com, ~1 KB",
          extra_required={"BRIGHTDATA_ZONE": settings.brightdata_zone}),
    Probe("brightdata_serp", "WEB_UNLOCKER_BRIGHTDATA_API_KEY",
          settings.web_unlocker_brightdata_api_key, _probe_brightdata_serp,
          "one Google SERP",
          extra_required={"BRIGHTDATA_SERP_ZONE": settings.brightdata_serp_zone}),
    Probe("brightdata_youtube", "WEB_UNLOCKER_BRIGHTDATA_API_KEY",
          settings.web_unlocker_brightdata_api_key, _probe_brightdata_youtube,
          "SLOW + pricey dataset scrape", opt_in_env="HEALTH_CHECK_YOUTUBE",
          timeout_s=300.0),
    Probe("binance", "BINANCE_API_KEY", settings.binance_api_key, _probe_binance,
          "free tier, 3 klines"),
]


def _has_secret(env_var: str, key_value: str) -> bool:
    return bool(os.getenv(env_var, "").strip() or (key_value or "").strip())


# ── The test ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("probe", PROBES, ids=lambda p: p.name)
async def test_paid_api_is_alive(probe: Probe) -> None:
    if probe.opt_in_env and not os.getenv(probe.opt_in_env, "").strip():
        _REPORTS.append(ProbeReport(probe.name, "SKIPPED", evidence=f"set {probe.opt_in_env}=1 to enable"))
        pytest.skip(f"{probe.name}: opt in with {probe.opt_in_env}=1 ({probe.note})")

    if not _has_secret(probe.env_var, probe.key_value):
        _REPORTS.append(ProbeReport(probe.name, "NO_KEY", evidence=f"{probe.env_var} unset"))
        pytest.skip(f"{probe.name}: {probe.env_var} is not configured")

    for extra_name, extra_value in probe.extra_required.items():
        if not _has_secret(extra_name, extra_value):
            _REPORTS.append(ProbeReport(probe.name, "NO_KEY", evidence=f"{extra_name} unset"))
            pytest.skip(f"{probe.name}: {extra_name} is not configured")

    started = time.perf_counter()
    try:
        evidence = await asyncio.wait_for(probe.run(), timeout=probe.timeout_s)
        elapsed = time.perf_counter() - started
        report = ProbeReport(probe.name, "OK", elapsed, _safe(evidence))
    except BaseException as exc:  # noqa: BLE001 - health check reports, never masks
        elapsed = time.perf_counter() - started
        report = ProbeReport(
            probe.name,
            _classify(exc),
            elapsed,
            error=_safe(f"{type(exc).__name__}: {exc}", 300),
        )

    _REPORTS.append(report)
    print(f"\n[{probe.name}] {report.status}  {report.latency_s:.2f}s  ({probe.note})")
    if report.evidence:
        print(f"  evidence : {report.evidence}")
    if report.error:
        print(f"  error    : {report.error}")

    assert report.status == "OK", (
        f"{probe.name} is not usable - status={report.status}: {report.error}"
    )


@pytest.fixture(scope="module", autouse=True)
def _print_health_summary():
    """Print one operator-readable table after every probe has run."""
    yield
    if not _REPORTS:
        return
    width = max(len(r.name) for r in _REPORTS)
    print("\n" + "=" * 72)
    print("PAID API HEALTH SUMMARY")
    print("=" * 72)
    for report in sorted(_REPORTS, key=lambda r: (r.status != "OK", r.name)):
        detail = report.error or report.evidence
        print(
            f"  {report.name:<{width}}  {report.status:<8} "
            f"{report.latency_s:>6.2f}s  {_safe(detail, 90)}"
        )
    broken = [r.name for r in _REPORTS if r.status not in ("OK", "NO_KEY", "SKIPPED")]
    print("-" * 72)
    print(f"  usable: {sum(1 for r in _REPORTS if r.status == 'OK')}/{len(_REPORTS)}"
          + (f"   BROKEN: {', '.join(broken)}" if broken else ""))
    print("=" * 72)
