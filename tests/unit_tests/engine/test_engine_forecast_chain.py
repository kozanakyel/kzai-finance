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
