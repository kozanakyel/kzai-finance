"""Unit tests for `ai/chains/engine_forecast_chain.py` — mapping + persist guard.

Zero LLM: the mapper path is exercised with `use_mapper=False` (θ must equal the
base exactly) and the persist contract with a fake store. Directional correctness
is never asserted — only bookkeeping.
"""
from __future__ import annotations

from datetime import date

import pytest

from ai.chains.engine_forecast_chain import (
    ENGINE_FORECAST_VERSION,
    forecast_to_record,
    persist_engine_forecast,
    run_engine_forecast,
    seed_base_for,
)
from ai.engine import EngineParams


async def _result(**overrides):
    defaults = dict(
        symbol="TESTUSDT",
        forecast_date=date(2026, 7, 25),
        closes=[100.0, 101.0, 102.0],
        base_theta=EngineParams(),
        theta_source="default-theta",
        use_mapper=False,
        replications=4,
        steps=10,
        source="test",
    )
    defaults.update(overrides)
    return await run_engine_forecast(**defaults)


def test_seed_base_is_the_date() -> None:
    assert seed_base_for(date(2026, 7, 25)) == 20260725


@pytest.mark.asyncio
async def test_no_mapper_runs_exactly_the_base_theta() -> None:
    theta = EngineParams(a_up=0.2, noise_sigma=0.008)
    result = await _result(base_theta=theta, theta_source="params-file:x.json")

    assert result.theta == theta.model_dump()
    assert result.signals is None
    assert result.mapper_fallback is None
    assert result.llm_calls == 0
    assert result.theta_source == "params-file:x.json"
    assert result.engine_version == ENGINE_FORECAST_VERSION
    assert result.seed_base == 20260725
    assert result.replications == 4
    assert result.latest_price == pytest.approx(102.0)


@pytest.mark.asyncio
async def test_same_date_same_theta_is_deterministic() -> None:
    a = await _result()
    b = await _result()
    assert a.short == b.short
    assert a.medium == b.medium


@pytest.mark.asyncio
async def test_forecast_to_record_field_mapping() -> None:
    result = await _result()
    record = forecast_to_record(result)

    assert record.symbol == "TESTUSDT"
    assert record.simulation_date == date(2026, 7, 25)
    assert record.engine_version == ENGINE_FORECAST_VERSION
    bias_map = {"UP": "bullish", "DOWN": "bearish", "NEUTRAL": "neutral"}
    assert record.final_short_term_bias == bias_map[result.short.direction]
    assert record.final_medium_term_bias == bias_map[result.medium.direction]
    assert record.final_confidence == pytest.approx(result.short.confidence)
    assert record.total_buy_pressure == pytest.approx(result.short.buy_fraction)
    assert record.total_sell_pressure == pytest.approx(result.short.sell_fraction)
    assert record.total_hold_percentage == pytest.approx(result.short.hold_fraction)
    assert record.weighted_capital_flow == pytest.approx(result.short.mean_excess_demand)
    assert record.dominant_emotion == result.short.dominant_state
    # The engine does not measure the headcount-vs-capital split: NULL, never 0.0.
    assert record.capital_weighted_herding is None
    assert record.herding_intensity == pytest.approx(result.short.mean_herding_intensity)
    # The payload must reproduce the full forecast (θ + seeds + verdicts).
    assert record.payload["theta"] == result.theta
    assert record.payload["seed_base"] == result.seed_base
    assert record.payload["short"]["direction"] == result.short.direction


@pytest.mark.asyncio
async def test_use_mapper_without_context_raises() -> None:
    with pytest.raises(ValueError):
        await _result(use_mapper=True)


# ── Regression: the fabricated-NEUTRAL XGBoost baseline ──────────────────────
#
# `_build_engine_map_context` builds its MarketSnapshot without a `prediction`,
# so `build_simulation_context` falls back to its "NEUTRAL"/0.5 placeholder. The
# forecast used to copy that off the context onto every row, which made
# `evaluate --engine engine-numeric-*` report an "XGBoost baseline" that was
# really an always-NEUTRAL forecaster (every v1/v2 row, 2026-07-25 onward).
# The echoed call must come from the caller, and stay NULL when there is none.

@pytest.mark.asyncio
async def test_ml_prediction_is_null_when_the_caller_supplies_none() -> None:
    result = await _result()
    assert result.ml_prediction is None
    assert result.ml_confidence is None
    assert result.ml_source is None

    record = forecast_to_record(result)
    assert record.ml_prediction is None
    assert record.ml_confidence is None


@pytest.mark.asyncio
async def test_ml_prediction_is_the_caller_supplied_real_call() -> None:
    result = await _result(
        ml_prediction="UP", ml_confidence=0.72, ml_source="simulation_run:abc"
    )
    assert result.ml_prediction == "UP"
    assert result.ml_confidence == pytest.approx(0.72)
    assert result.ml_source == "simulation_run:abc"

    record = forecast_to_record(result)
    assert record.ml_prediction == "UP"
    assert record.ml_confidence == pytest.approx(0.72)


@pytest.mark.asyncio
async def test_context_placeholder_never_leaks_onto_the_row() -> None:
    """A context is only a θ-tilt input — its ML placeholder is not a forecast."""
    from ai.schemas.simulation.simulation_context import SimulationContext

    context = SimulationContext(
        symbol="TESTUSDT",
        asset="Test",
        simulation_date=date(2026, 7, 25),
        latest_price=102.0,
        price_change_24h_pct=1.0,
        price_change_7d_pct=2.0,
        volatility=3.0,
    )
    # The placeholder the old code copied onto every row.
    assert context.ml_prediction == "NEUTRAL"
    assert context.ml_confidence == pytest.approx(0.5)

    result = await _result(context=context, use_mapper=False)
    assert result.ml_prediction is None
    assert result.ml_confidence is None


@pytest.mark.asyncio
async def test_empty_closes_raise() -> None:
    with pytest.raises(ValueError):
        await _result(closes=[])


# ── Persist guard ────────────────────────────────────────────────────────────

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
    result = await _result()
    store = _FakeStore()
    record = await persist_engine_forecast(result, store)

    assert record is not None
    assert len(store.written) == 1
    assert store.written[0].run_id == record.run_id


@pytest.mark.asyncio
async def test_persist_failure_returns_none_instead_of_raising() -> None:
    result = await _result()
    record = await persist_engine_forecast(result, _FakeStore(fail=True))
    assert record is None
