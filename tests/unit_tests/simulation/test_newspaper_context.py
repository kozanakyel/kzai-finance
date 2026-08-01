"""Plan 014: newspaper digest in the context + per-archetype slice injection."""
from __future__ import annotations

import json
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest

from ai.agents.simulation.financial_personality_agent import FinancialPersonalityAgent
from ai.chains.financial_simulation_chain import build_simulation_context
from ai.config.ai_settings import LLMModelServiceConfig
from ai.config.simulation_config import (
    DEFAULT_PERSONALITY_PROFILES,
    PERSONALITY_NEWSPAPER_SECTIONS,
)
from ai.schemas.crypto.newspaper_digest import NEWSPAPER_THEMES
from ai.schemas.simulation.personality import FinancialPersonalityType
from ai.schemas.simulation.simulation_context import SimulationContext
from core.domain.entities import DailyPrice
from core.domain.reporting import MarketSnapshot
from core.llm import IChatCompletionModel

DIGEST = {t: f"{t} briefing" for t in NEWSPAPER_THEMES}


def _price(day: date) -> DailyPrice:
    return DailyPrice(
        date=day, open=90_000, high=95_000, low=89_000, close=94_000,
        volume=1e9, buy_volume=5e8, sell_volume=5e8,
        price_change_pct=2.0, volatility=4.0, buy_sell_ratio=0.5,
    )


def _snapshot() -> MarketSnapshot:
    day = date(2026, 8, 1)
    price = _price(day)
    return MarketSnapshot(
        symbol="BTCUSDT", asset="Bitcoin", report_date=day, lookback_days=30,
        prices=[price], latest_price=price,
    )


# ── Section map contract ─────────────────────────────────────────────────────

def test_every_archetype_has_sections_on_the_pinned_theme_set() -> None:
    assert set(PERSONALITY_NEWSPAPER_SECTIONS) == set(FinancialPersonalityType)
    for ptype, sections in PERSONALITY_NEWSPAPER_SECTIONS.items():
        assert sections, f"{ptype} reads no sections"
        for theme in sections:
            assert theme in NEWSPAPER_THEMES, f"{ptype}: unknown theme {theme}"


def test_differential_exposure_is_real() -> None:
    """At least one theme must NOT be universal — otherwise slicing is theater."""
    all_sections = [set(s) for s in PERSONALITY_NEWSPAPER_SECTIONS.values()]
    union = set().union(*all_sections)
    intersection = set(NEWSPAPER_THEMES).intersection(*all_sections)
    assert union == set(NEWSPAPER_THEMES), "some theme is read by nobody"
    assert intersection != set(NEWSPAPER_THEMES), "every archetype reads everything"


# ── Context builder ──────────────────────────────────────────────────────────

def test_context_carries_digest_when_provided() -> None:
    ctx = build_simulation_context(_snapshot(), newspaper_digest=DIGEST)
    assert ctx.newspaper_digest == DIGEST
    assert not any("newspaper" in w.lower() for w in ctx.warnings)


def test_missing_digest_is_null_and_disclosed() -> None:
    ctx = build_simulation_context(_snapshot())
    assert ctx.newspaper_digest is None
    assert any("newspaper" in w.lower() for w in ctx.warnings)


def test_degraded_no_price_context_still_carries_digest_field() -> None:
    snapshot = MarketSnapshot(
        symbol="BTCUSDT", asset="Bitcoin",
        report_date=date(2026, 8, 1), lookback_days=30,
    )
    ctx = build_simulation_context(snapshot, newspaper_digest=DIGEST)
    assert ctx.newspaper_digest == DIGEST


# ── Slice injection in the personality agent ─────────────────────────────────

def _mock_config(captured: dict) -> LLMModelServiceConfig:
    async def _capture(**kwargs):
        captured["user_prompt"] = kwargs.get("user_prompt", "")
        return json.dumps({
            "personality_type": "fomo_trader",
            "action": "BUY",
            "confidence": 0.8,
            "capital_flow_score": 0.7,
            "time_horizon": "short_term",
            "risk_level": "high",
            "reasoning": "test",
        })

    mock_service = MagicMock(spec=IChatCompletionModel)
    mock_service.create_chat_completion = AsyncMock(side_effect=_capture)
    config = MagicMock(spec=LLMModelServiceConfig)
    config.service = mock_service
    config.system_prompt = "test"
    config.model = "gpt-5-mini"
    config.max_tokens = 10_000
    config.response_format = {"type": "json_object"}
    return config


def _context(digest: dict | None) -> SimulationContext:
    return SimulationContext(
        symbol="BTCUSDT", asset="Bitcoin", simulation_date=date(2026, 8, 1),
        latest_price=94_000.0, price_change_24h_pct=2.0, price_change_7d_pct=5.0,
        volatility=4.0, newspaper_digest=digest,
    )


@pytest.mark.asyncio
async def test_fomo_trader_gets_only_its_sections_and_not_the_full_digest() -> None:
    profile = next(p for p in DEFAULT_PERSONALITY_PROFILES
                   if p.type == FinancialPersonalityType.FOMO_TRADER)
    captured: dict = {}
    agent = FinancialPersonalityAgent(profile=profile, config=_mock_config(captured))
    await agent.run(_context(DIGEST))

    payload = json.loads(captured["user_prompt"].split("\n\n")[1])
    assert "newspaper_digest" not in payload, "full digest must not reach a personality"
    sections = payload["newspaper_sections"]
    assert set(sections) == set(PERSONALITY_NEWSPAPER_SECTIONS[FinancialPersonalityType.FOMO_TRADER])
    assert sections["social_pulse"] == "social_pulse briefing"
    assert "macro_economic" not in sections  # the FOMO trader does not read macro


@pytest.mark.asyncio
async def test_whale_never_receives_the_social_feed() -> None:
    profile = next(p for p in DEFAULT_PERSONALITY_PROFILES
                   if p.type == FinancialPersonalityType.WHALE_ACCUMULATOR)
    captured: dict = {}
    agent = FinancialPersonalityAgent(profile=profile, config=_mock_config(captured))
    await agent.run(_context(DIGEST))
    payload = json.loads(captured["user_prompt"].split("\n\n")[1])
    assert "social_pulse" not in payload["newspaper_sections"]


@pytest.mark.asyncio
async def test_no_paper_serializes_as_null_sections() -> None:
    profile = DEFAULT_PERSONALITY_PROFILES[0]
    captured: dict = {}
    agent = FinancialPersonalityAgent(profile=profile, config=_mock_config(captured))
    await agent.run(_context(None))
    payload = json.loads(captured["user_prompt"].split("\n\n")[1])
    assert payload["newspaper_sections"] is None
    assert "newspaper_digest" not in payload


@pytest.mark.asyncio
async def test_partially_null_digest_drops_null_themes_from_the_slice() -> None:
    digest = dict(DIGEST)
    digest["social_pulse"] = None
    profile = next(p for p in DEFAULT_PERSONALITY_PROFILES
                   if p.type == FinancialPersonalityType.FOMO_TRADER)
    captured: dict = {}
    agent = FinancialPersonalityAgent(profile=profile, config=_mock_config(captured))
    await agent.run(_context(digest))
    payload = json.loads(captured["user_prompt"].split("\n\n")[1])
    # market_analysis survives; the null social_pulse is dropped, not faked.
    assert payload["newspaper_sections"] == {"market_analysis": "market_analysis briefing"}
