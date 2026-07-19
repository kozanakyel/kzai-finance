"""Unit tests for WS2 result → record mapping and the persistence guard.

No database and no LLM. The database round-trip lives in
`tests/unit_tests/db_tests/test_simulation_repository.py`.
"""
from __future__ import annotations

from datetime import date, datetime

import pytest

from ai.chains.financial_simulation_chain import (
    SIMULATION_ENGINE_VERSION,
    persist_simulation_result,
    simulation_result_to_record,
)
from ai.schemas.simulation.game_theory import GameTheoryEvaluation, TrapType
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.personality import (
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
)
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.scenario import OracleScenarioSet, ScenarioType
from ai.schemas.simulation.simulation_result import SimulationResult


def _make_result(**overrides) -> SimulationResult:
    pressure = MarketPressureResult(
        total_buy_pressure=0.62,
        total_sell_pressure=0.18,
        total_hold_percentage=0.20,
        weighted_capital_flow=0.44,
        dominant_emotion="greed",
        net_market_bias="bullish",
        bias_strength=0.72,
        decisions=[
            PersonalityDecision(
                personality_type=FinancialPersonalityType.FOMO_TRADER,
                action=MarketAction.BUY,
                confidence=0.8,
                capital_flow_score=0.6,
                market_impact=0.08,
                reasoning="Momentum is running and I refuse to watch it without me.",
            )
        ],
        herding_intensity=0.67,
        herding_direction=0.67,
        capital_weighted_herding=-0.20,
    )
    base = dict(
        symbol="BTCUSDT",
        simulation_date=date(2026, 7, 5),
        market_pressure=pressure,
        scenarios=OracleScenarioSet(
            dominant_scenario=ScenarioType.BULL, overall_confidence=0.6
        ),
        game_theory=GameTheoryEvaluation(
            trap_type=TrapType.BULL_TRAP, trap_probability=0.71, short_term_bias="bearish"
        ),
        market_maker=MarketMakerDecision(short_term_bias="bearish", utility_score=0.68),
        final_short_term_bias="bearish",
        final_medium_term_bias="neutral",
        final_confidence=0.66,
        generated_at=datetime(2026, 7, 5, 12, 0, 0),
        ml_prediction="UP",
        ml_confidence=0.72,
        latest_price=95_000.0,
    )
    base.update(overrides)
    return SimulationResult(**base)


# ── Mapping ──────────────────────────────────────────────────────────────────

def test_record_copies_every_scalar_faithfully() -> None:
    result = _make_result()
    record = simulation_result_to_record(result)

    assert record.symbol == "BTCUSDT"
    assert record.simulation_date == date(2026, 7, 5)
    assert record.generated_at == datetime(2026, 7, 5, 12, 0, 0)
    assert record.final_short_term_bias == "bearish"
    assert record.final_medium_term_bias == "neutral"
    assert record.final_confidence == pytest.approx(0.66)
    assert record.total_buy_pressure == pytest.approx(0.62)
    assert record.total_sell_pressure == pytest.approx(0.18)
    assert record.total_hold_percentage == pytest.approx(0.20)
    assert record.weighted_capital_flow == pytest.approx(0.44)
    assert record.dominant_emotion == "greed"
    assert record.net_market_bias == "bullish"


def test_record_carries_the_herding_measures() -> None:
    record = simulation_result_to_record(_make_result())
    assert record.herding_intensity == pytest.approx(0.67)
    assert record.herding_direction == pytest.approx(0.67)
    assert record.capital_weighted_herding == pytest.approx(-0.20)


def test_record_echoes_the_ml_baseline_fields() -> None:
    """Without these the stored row cannot be scored against XGBoost on its own."""
    record = simulation_result_to_record(_make_result())
    assert record.ml_prediction == "UP"
    assert record.ml_confidence == pytest.approx(0.72)
    assert record.latest_price == pytest.approx(95_000.0)


def test_unmeasured_herding_stays_null_in_the_record() -> None:
    result = _make_result()
    result.market_pressure.herding_intensity = None
    result.market_pressure.herding_direction = None
    result.market_pressure.capital_weighted_herding = None

    record = simulation_result_to_record(result)
    assert record.herding_intensity is None
    assert record.herding_direction is None
    assert record.capital_weighted_herding is None


def test_record_is_stamped_with_the_engine_version() -> None:
    record = simulation_result_to_record(_make_result())
    assert record.engine_version == SIMULATION_ENGINE_VERSION


def test_each_call_mints_a_distinct_run_id() -> None:
    """Two runs of the same day must never collide onto one row."""
    result = _make_result()
    assert simulation_result_to_record(result).run_id != simulation_result_to_record(result).run_id


def test_payload_round_trips_back_into_an_equal_result() -> None:
    """WS5 renders personality cards and panels straight from the payload."""
    result = _make_result()
    record = simulation_result_to_record(result)

    restored = SimulationResult.model_validate(record.payload)
    assert restored == result
    assert restored.market_pressure.decisions[0].reasoning == (
        "Momentum is running and I refuse to watch it without me."
    )


# ── Persistence guard (D5) ───────────────────────────────────────────────────

class _FakeStore:
    """Minimal IDataStore stand-in: records what was written, or explodes."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.written: list = []

    async def upsert_simulations(self, records) -> None:
        if self.fail:
            raise RuntimeError("connection refused")
        self.written.extend(records)


@pytest.mark.asyncio
async def test_persist_writes_the_record_and_returns_it() -> None:
    store = _FakeStore()
    record = await persist_simulation_result(_make_result(), store)

    assert record is not None
    assert len(store.written) == 1
    assert store.written[0].run_id == record.run_id


@pytest.mark.asyncio
async def test_persist_failure_returns_none_instead_of_raising() -> None:
    """The run already cost real money — a dead database must not throw it away."""
    record = await persist_simulation_result(_make_result(), _FakeStore(fail=True))
    assert record is None
