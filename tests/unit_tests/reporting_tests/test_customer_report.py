"""Unit tests for the customer behavioral report (plan 011).

LLM services are mocked at the service level (repo rule); the DB is a fake
store object so bundle assembly is exercised without a network. The PDF smoke
test renders real charts + a real PDF into tmp_path.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from ai.agents.reporting.customer_narrative_agent import CustomerNarrativeAgent
from ai.chains.customer_report_chain import (
    build_customer_bundle,
    narrative_facts,
)
from ai.chains.engine_forecast_chain import ENGINE_FORECAST_VERSION
from ai.chains.financial_simulation_chain import SIMULATION_ENGINE_VERSION
from ai.schemas.reporting.customer_narrative import CustomerNarrative
from ai.services.reporting.customer_report_translation_service import (
    CustomerReportTranslationService,
)
from core.domain.calibration_record import CalibrationRunRecord
from core.domain.entities import DailyPrice, DailySentiment
from core.domain.simulation_record import SimulationRunRecord

SYMBOL = "TESTUSDT"
TODAY = date(2026, 7, 25)


def _price(day: date, close: float) -> DailyPrice:
    return DailyPrice(
        date=day, open=close, high=close * 1.02, low=close * 0.98, close=close,
        volume=1000.0, buy_volume=520.0, sell_volume=480.0,
        price_change_pct=0.5, volatility=2.1, buy_sell_ratio=0.52,
    )


def _llm_run(day: date, generated_hour: int = 12) -> SimulationRunRecord:
    return SimulationRunRecord(
        symbol=SYMBOL, simulation_date=day,
        generated_at=datetime(day.year, day.month, day.day, generated_hour),
        engine_version=SIMULATION_ENGINE_VERSION,
        final_short_term_bias="bullish", final_medium_term_bias="neutral",
        final_confidence=0.62, total_buy_pressure=0.55, total_sell_pressure=0.25,
        total_hold_percentage=0.20, weighted_capital_flow=0.3,
        dominant_emotion="greed", net_market_bias="bullish",
        herding_intensity=0.5, herding_direction=0.5, capital_weighted_herding=-0.1,
        ml_prediction="UP", ml_confidence=0.7, latest_price=95_000.0,
        payload={
            "market_maker": {
                "short_term_bias": "bearish", "long_term_bias": "neutral",
                "preferred_strategy": "Push up, then distribute",
                "liquidity_hunt_zone": "Stops below $92k",
                "crowded_side": "long", "utility_score": 0.6,
                "risk_to_strategy": "Spot demand absorbs the sweep",
            },
            "game_theory": {
                "trap_type": "bull_trap", "trap_probability": 0.4,
                "dominant_group": "whales", "payoff_summary": "Whales win a dip",
                "strategic_interpretation": "Crowded longs are exit liquidity",
                "medium_term_risk": "high",
            },
            "scenarios": {
                "scenarios": [
                    {"scenario_type": "bull", "probability": 0.35,
                     "price_target_pct": 5.0, "key_catalyst": "ETF flows",
                     "narrative": "x", "invalidation_condition": "loses $90k"},
                    {"scenario_type": "bear", "probability": 0.25,
                     "price_target_pct": -6.0, "key_catalyst": "Macro",
                     "narrative": "y", "invalidation_condition": "reclaims $97k"},
                ]
            },
            "invalidation_condition": "Close below $90k",
            "risk_warning": "Elevated leverage",
        },
    )


def _engine_run(day: date) -> SimulationRunRecord:
    return SimulationRunRecord(
        symbol=SYMBOL, simulation_date=day,
        generated_at=datetime(day.year, day.month, day.day, 13),
        engine_version=ENGINE_FORECAST_VERSION,
        final_short_term_bias="bearish", final_medium_term_bias="neutral",
        final_confidence=0.55, total_buy_pressure=0.4, total_sell_pressure=0.45,
        total_hold_percentage=0.15, weighted_capital_flow=-0.05,
        dominant_emotion="fundamentalist", net_market_bias="bearish",
        herding_intensity=0.3, herding_direction=-0.2,
        ml_prediction="UP", ml_confidence=0.7, latest_price=95_000.0,
        payload={
            "short": {"direction": "DOWN", "confidence": 0.55, "n_replications": 64},
            "medium": {"direction": "NEUTRAL", "confidence": 0.4, "n_replications": 64},
            "theta_source": "calibration_run:abc",
        },
    )


def _calibration() -> CalibrationRunRecord:
    return CalibrationRunRecord(
        symbol=SYMBOL, calibration_date=TODAY - timedelta(days=1),
        generated_at=datetime(2026, 7, 24, 3), calibrator_version="ga-v1",
        source="db", window=400, holdout=150, closes_loaded=550,
        elapsed_seconds=1200.0, ga_seed=7, engine_seed=11,
        best_fitness=1.2, default_fitness=2.4,
        calibrated_oos_fitness=1.5, default_oos_fitness=2.1,
        verdict="MET", run_dir="20260724_ga",
    )


class FakeStore:
    """Just the read surface build_customer_bundle touches."""

    def __init__(self, prices, sims, calibration, sentiments):
        self._prices = prices
        self._sims = sims
        self._calibration = calibration
        self._sentiments = sentiments

    async def fetch_all_prices(self, symbol):
        return self._prices

    async def fetch_all_simulations(self, symbol):
        return self._sims

    async def fetch_latest_met_calibration(self, symbol):
        return self._calibration

    async def fetch_sentiments(self, symbol, start_date, end_date):
        return [s for s in self._sentiments if start_date <= s.date <= end_date]


def _full_store() -> FakeStore:
    prices = [_price(TODAY - timedelta(days=i), 90_000 + 100 * i) for i in range(40, -1, -1)]
    sims = [_llm_run(TODAY - timedelta(days=i)) for i in range(5)] + [
        _engine_run(TODAY - timedelta(days=i)) for i in range(3)
    ]
    sentiment = DailySentiment(
        date=TODAY, politics_sentiment=0.1, fed_sentiment=-0.2,
        trader_sentiment=0.3, bitcoin_sentiment=0.4, overall_sentiment=0.2,
        raw_news="raw", explanation="Sentiment improved on ETF inflows.",
    )
    return FakeStore(prices, sims, _calibration(), [sentiment])


# ── Bundle assembly ──────────────────────────────────────────────────────────

async def test_bundle_full_store():
    bundle = await build_customer_bundle(_full_store(), SYMBOL)
    assert bundle.report_date == TODAY
    assert bundle.simulation_run is not None
    assert bundle.engine_run is not None
    assert bundle.calibration is not None
    assert bundle.latest_sentiment is not None
    assert bundle.missing == []
    # engine rows never leak into the LLM history and vice versa
    assert all(r.engine_version == SIMULATION_ENGINE_VERSION for r in bundle.recent_llm_runs)
    assert all(r.engine_version == ENGINE_FORECAST_VERSION for r in bundle.recent_engine_runs)


async def test_bundle_one_run_per_day_latest_wins():
    early = _llm_run(TODAY, generated_hour=8)
    late = _llm_run(TODAY, generated_hour=20)
    store = FakeStore([_price(TODAY, 95_000.0)], [early, late], None, [])
    bundle = await build_customer_bundle(store, SYMBOL)
    assert len(bundle.recent_llm_runs) == 1
    assert bundle.simulation_run.run_id == late.run_id


async def test_bundle_empty_store_names_whats_missing():
    bundle = await build_customer_bundle(FakeStore([], [], None, []), SYMBOL)
    for section in ("llm_simulation", "numeric_engine", "calibration", "sentiment", "prices"):
        assert section in bundle.missing
    facts = narrative_facts(bundle)
    assert facts["llm_simulation"] is None
    assert facts["price"]["latest_close"] is None


# ── Facts stay faithful to the rows ──────────────────────────────────────────

async def test_narrative_facts_quote_stored_values():
    bundle = await build_customer_bundle(_full_store(), SYMBOL)
    facts = narrative_facts(bundle)
    sim = facts["llm_simulation"]
    assert sim["market_maker"]["crowded_side"] == "long"
    assert sim["game_theory"]["trap_type"] == "bull_trap"
    assert facts["numeric_engine"]["n_replications"] == 64
    assert facts["numeric_engine"]["direction"] == "DOWN"
    assert facts["calibration"]["verdict"] == "MET"
    # herding stays nullable — never coerced to 0.0
    assert sim["capital_weighted_herding"] == -0.1
    tr = facts["track_record"]
    assert "small_sample_caveat" in tr


# ── Agent fallback ───────────────────────────────────────────────────────────

async def test_agent_returns_service_output():
    service = AsyncMock()
    service.execute.return_value = CustomerNarrative(
        executive_summary="fine", language="en", fallback=False
    )
    agent = CustomerNarrativeAgent(service=service)
    narrative = await agent.run({"symbol": SYMBOL})
    assert narrative.executive_summary == "fine"
    assert narrative.fallback is False


async def test_agent_fallback_never_raises():
    service = AsyncMock()
    service.execute.side_effect = RuntimeError("llm down")
    agent = CustomerNarrativeAgent(service=service)
    bundle = await build_customer_bundle(_full_store(), SYMBOL)
    narrative = await agent.run(narrative_facts(bundle))
    assert narrative.fallback is True
    assert SYMBOL in narrative.executive_summary
    # centerpiece survives the fallback path
    assert "bull_trap" in narrative.simulation_reading
    assert "long" in narrative.simulation_reading


# ── Translation never raises ─────────────────────────────────────────────────

async def test_translation_failure_ships_english():
    openai = AsyncMock()
    openai.create_chat_completion.side_effect = RuntimeError("boom")
    service = CustomerReportTranslationService(openai_service=openai)
    original = CustomerNarrative(executive_summary="hello", language="en")
    result = await service.execute(json.dumps(
        {"narrative": original.model_dump(), "target_language": "tr"},
        ensure_ascii=False,
    ))
    assert result.language == "en"
    assert result.executive_summary == "hello"


async def test_translation_success_keeps_structure():
    translated = {
        "executive_summary": "merhaba",
        "observations": ["a", "b"],
    }
    openai = AsyncMock()
    openai.create_chat_completion.return_value = json.dumps(translated)
    service = CustomerReportTranslationService(openai_service=openai)
    original = CustomerNarrative(
        executive_summary="hello", observations=["x", "y"], language="en"
    )
    result = await service.execute(json.dumps(
        {"narrative": original.model_dump(), "target_language": "tr"},
        ensure_ascii=False,
    ))
    assert result.language == "tr"
    assert result.executive_summary == "merhaba"
    assert result.observations == ["a", "b"]
    # untouched fields keep the English original rather than going blank
    assert result.market_reading == original.market_reading


# ── Glossary ─────────────────────────────────────────────────────────────────

def test_glossary_selects_only_present_terms():
    from infra.reporting.customer_glossary import select_glossary

    entries = select_glossary(["herding intensity rose", "the trap probability"], "en")
    titles = " ".join(t for t, _ in entries)
    assert "Herding" in titles
    assert "trap" in titles.lower()
    assert "RSI" not in titles


def test_glossary_language_fallback():
    from infra.reporting.customer_glossary import select_glossary

    tr = select_glossary(["genetic algorithm calibration"], "tr")
    assert tr and "Genetik" in tr[0][0]


# ── Chart + PDF smoke test (real matplotlib + reportlab, tmp output) ─────────

async def test_pdf_smoke(tmp_path):
    from infra.reporting.customer_chart_builder import CustomerChartBuilder
    from infra.reporting.customer_pdf_renderer import CustomerPdfRenderer

    bundle = await build_customer_bundle(_full_store(), SYMBOL)
    charts = CustomerChartBuilder().build(bundle, tmp_path)
    assert {c.key for c in charts} == {
        "price_volume", "pressure_herding", "verdict_strip",
        "scenarios", "sentiment_dims", "ga_fitness",
    }
    for chart in charts:
        assert chart.path.exists() and chart.path.stat().st_size > 0

    narrative = CustomerNarrative(
        executive_summary="Summary with herding and trap probability.",
        simulation_reading="Crowded side long; liquidity hunt below.",
        language="tr",
    )
    pdf_path = CustomerPdfRenderer().write(
        bundle, narrative, charts, tmp_path, filename="report_tr.pdf"
    )
    assert pdf_path.exists() and pdf_path.stat().st_size > 1000
