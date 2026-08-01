"""Weekly review chain + agent (plan 013) — pure synthetic fixtures, zero cost.

The chain's promise: the LLM writes prose only, every number in the facts dict
comes from the digest or verbatim from stored payloads, and a dead LLM still
yields a complete review (fallback template, flagged as such).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from ai.agents.reporting.weekly_review_agent import WeeklyReviewAgent
from ai.chains.weekly_report_chain import weekly_review_facts
from ai.ml.weekly_digest import build_weekly_digest
from ai.schemas.reporting.weekly_review import WeeklyReview
from core.domain.entities import DailyPrice
from core.domain.simulation_record import SimulationRunRecord
from core.exceptions.errors import ExternalAPIError

START = date(2026, 6, 1)
ENGINE = "phase3b-horizons"
NUMERIC_ENGINE = "engine-numeric-v2"


def _price(day_offset: int, close: float) -> DailyPrice:
    return DailyPrice(
        date=START + timedelta(days=day_offset),
        open=close, high=close, low=close, close=close,
        volume=1.0, buy_volume=0.5, sell_volume=0.5,
        price_change_pct=0.0, volatility=0.0, buy_sell_ratio=1.0,
    )


def _run(
    day_offset: int,
    bias: str,
    engine: str = ENGINE,
    payload: dict | None = None,
) -> SimulationRunRecord:
    return SimulationRunRecord(
        run_id=__import__("uuid").uuid4(),
        symbol="TESTUSDT",
        simulation_date=START + timedelta(days=day_offset),
        generated_at=datetime(2026, 6, 1 + day_offset, 12, 0, 0),
        engine_version=engine,
        final_short_term_bias=bias,
        final_medium_term_bias=bias,
        final_confidence=0.5,
        total_buy_pressure=0.4, total_sell_pressure=0.3, total_hold_percentage=0.3,
        weighted_capital_flow=0.1, dominant_emotion="greed", net_market_bias="bullish",
        ml_prediction="NEUTRAL",
        payload=payload or {},
    )


PAYLOAD = {
    "market_maker": {
        "crowded_side": "short",
        "liquidity_hunt_zone": "67000-68000 (short stops above spot)",
        "preferred_strategy": "squeeze the shorts",
    },
    "game_theory": {
        "trap_type": "bear_trap",
        "trap_probability": 0.72,
        "dominant_group": "market_maker",
        "strategic_interpretation": "shorts are crowded",
    },
    "scenarios": {
        "scenarios": [
            {
                "scenario_type": "short_squeeze",
                "probability": 0.4,
                "price_target_pct": 5.0,
                "key_catalyst": "forced covering",
                "invalidation_condition": "close below 60k",
            }
        ]
    },
    "invalidation_condition": "close below 60k",
    "risk_warning": "high trap probability",
}

CLOSES = [100.0, 105.0, 99.75, 99.8, 99.9, 100.0, 100.1, 100.2]


def _fixture() -> tuple:
    runs = [
        _run(0, "bullish", payload=PAYLOAD),
        _run(1, "bearish"),                       # no payload: MM/GT fields None
        _run(2, "neutral", engine=NUMERIC_ENGINE),  # other engine: excluded
    ]
    prices = [_price(i, c) for i, c in enumerate(CLOSES)]
    digest = build_weekly_digest(
        runs, prices, week_ending=START + timedelta(days=6), engine_version=ENGINE
    )
    return runs, digest


def test_facts_quote_payload_calls_and_flag_gaps() -> None:
    runs, digest = _fixture()
    facts = weekly_review_facts(digest, runs)

    assert facts["engine_version"] == ENGINE
    assert len(facts["days"]) == 2  # numeric-engine run excluded
    day0 = facts["days"][0]
    assert day0["trap_type"] == "bear_trap"
    assert day0["trap_probability"] == pytest.approx(0.72)
    assert day0["crowded_side"] == "short"
    day1 = facts["days"][1]
    assert day1["trap_type"] is None  # no payload — reported as absent, not invented

    outlook = facts["latest_outlook"]
    assert outlook is not None
    assert outlook["scenarios"][0]["type"] == "short_squeeze"
    assert outlook["invalidation_condition"] == "close below 60k"
    # Sentiment was not supplied — flagged, never faked.
    assert "sentiment" in facts["missing"]

    scoring = facts["week_scoring"]["short"]
    assert scoring["n_evaluated"] == digest.short_report.n_evaluated
    assert scoring["hit_rate"] == pytest.approx(digest.short_report.hit_rate)


def test_facts_outlook_missing_when_no_full_payload_in_week() -> None:
    runs = [_run(0, "bullish"), _run(1, "bearish")]
    prices = [_price(i, c) for i, c in enumerate(CLOSES)]
    digest = build_weekly_digest(
        runs, prices, week_ending=START + timedelta(days=6), engine_version=ENGINE
    )
    facts = weekly_review_facts(digest, runs)
    assert facts["latest_outlook"] is None
    assert "outlook_payload" in facts["missing"]


async def test_agent_returns_service_review_verbatim() -> None:
    review = WeeklyReview(headline="test headline", week_reviewed="fine week")
    service = AsyncMock()
    service.execute = AsyncMock(return_value=review)
    agent = WeeklyReviewAgent(service=service)

    result = await agent.run({"symbol": "TESTUSDT"})
    assert result is review
    service.execute.assert_awaited_once()


def test_pdf_renderer_writes_a_real_document(tmp_path) -> None:
    """Digest + review → PDF on disk; review=None must also render (digest-only)."""
    from infra.reporting.weekly_pdf_renderer import WeeklyPdfRenderer

    runs, digest = _fixture()
    review = WeeklyReview(
        headline="Two hits, one miss; the week closed lower.",
        week_reviewed="Day by day text.",
        behavioral_story="Crowd story.",
        next_week_outlook="Scenario framing.",
        watch_items=["Pending bear trap resolution."],
        risk_note="Not financial advice.",
    )
    with_review = WeeklyPdfRenderer().write_weekly(digest, review, tmp_path)
    digest_only = WeeklyPdfRenderer().write_weekly(
        digest, None, tmp_path, filename="digest_only.pdf"
    )

    assert with_review.exists() and with_review.stat().st_size > 2_000
    assert digest_only.exists() and digest_only.stat().st_size > 1_500
    assert with_review.read_bytes()[:5] == b"%PDF-"


async def test_agent_falls_back_deterministically_when_service_dies() -> None:
    service = AsyncMock()
    service.execute = AsyncMock(side_effect=ExternalAPIError("llm down"))
    agent = WeeklyReviewAgent(service=service)

    runs, digest = _fixture()
    facts = weekly_review_facts(digest, runs)
    result = await agent.run(facts)

    assert result.fallback is True
    assert result.language == "en"
    # The template quotes the digest, never invents: symbol and week must appear.
    assert "TESTUSDT" in result.headline
    assert result.risk_note  # never empty — carries the not-financial-advice line
