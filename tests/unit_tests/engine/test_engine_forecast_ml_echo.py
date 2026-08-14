"""Regression tests for the engine forecast's echoed XGBoost call.

`_build_engine_map_context` builds its `MarketSnapshot` without a `prediction`,
so `build_simulation_context` substitutes its "NEUTRAL"/0.5 placeholder. The
forecast used to copy that placeholder onto every `engine-numeric-*` row, which
made `evaluate --engine engine-numeric-v2` report an "XGBoost baseline" that was
really an always-NEUTRAL forecaster (every v1/v2 row, 2026-07-25 onward).

The echoed call now comes from the day's LLM-chain row — the only place the real
prediction exists without re-paying for the analysis chain — and stays NULL when
there is none. Zero LLM, zero network: the store is a stub.
"""
from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

import main
from core.domain.simulation_record import SimulationRunRecord


LLM_ENGINE = "phase3c-newspaper"
ENGINE_ENGINE = "engine-numeric-v3"
DAY = date(2026, 8, 13)


def _row(
    engine_version: str,
    ml_prediction: str | None,
    ml_confidence: float | None = 0.7,
    generated_at: datetime | None = None,
) -> SimulationRunRecord:
    return SimulationRunRecord(
        run_id=uuid4(),
        symbol="BTCUSDT",
        simulation_date=DAY,
        generated_at=generated_at or datetime(2026, 8, 13, 18, 5, 0),
        engine_version=engine_version,
        final_short_term_bias="bullish",
        final_medium_term_bias="bullish",
        final_confidence=0.6,
        total_buy_pressure=0.4,
        total_sell_pressure=0.3,
        total_hold_percentage=0.3,
        weighted_capital_flow=0.1,
        dominant_emotion="greed",
        net_market_bias="bullish",
        ml_prediction=ml_prediction,
        ml_confidence=ml_confidence,
    )


class _StubStore:
    """Minimal store: returns fixed rows, or explodes on demand."""

    def __init__(self, rows: list[SimulationRunRecord], fail: bool = False) -> None:
        self.rows = rows
        self.fail = fail

    async def initialize(self) -> None:
        return None

    async def fetch_simulations(self, symbol, start, end):
        if self.fail:
            raise RuntimeError("connection refused")
        return list(self.rows)


async def test_reads_the_real_prediction_off_the_llm_chain_row() -> None:
    store = _StubStore([_row(LLM_ENGINE, "UP", 0.72)])

    prediction, source = await main._load_todays_ml_prediction(
        "BTCUSDT", DAY, store=store
    )

    assert prediction is not None
    assert prediction.predicted_direction.value == "UP"
    assert prediction.confidence == 0.72
    assert prediction.prediction_date == DAY
    assert source is not None and source.startswith("simulation_run:")


async def test_engine_rows_are_not_a_source_for_their_own_echo() -> None:
    """Engine rows echo this same value — reading them back would be circular."""
    store = _StubStore([_row(ENGINE_ENGINE, "DOWN", 0.9)])

    prediction, source = await main._load_todays_ml_prediction(
        "BTCUSDT", DAY, store=store
    )

    assert prediction is None
    assert source is None


async def test_no_same_day_run_yields_null_not_a_fabricated_neutral() -> None:
    prediction, source = await main._load_todays_ml_prediction(
        "BTCUSDT", DAY, store=_StubStore([])
    )

    assert prediction is None
    assert source is None


async def test_llm_row_without_a_prediction_yields_null() -> None:
    store = _StubStore([_row(LLM_ENGINE, None, None)])

    prediction, _ = await main._load_todays_ml_prediction("BTCUSDT", DAY, store=store)

    assert prediction is None


async def test_newest_llm_row_of_the_day_wins() -> None:
    """`simulation_runs` is append-only — a re-run appends, so pick the latest."""
    store = _StubStore(
        [
            _row(LLM_ENGINE, "UP", 0.6, datetime(2026, 8, 13, 18, 5, 0)),
            _row(LLM_ENGINE, "DOWN", 0.8, datetime(2026, 8, 13, 21, 0, 0)),
        ]
    )

    prediction, _ = await main._load_todays_ml_prediction("BTCUSDT", DAY, store=store)

    assert prediction is not None
    assert prediction.predicted_direction.value == "DOWN"
    assert prediction.confidence == 0.8


async def test_a_broken_store_degrades_to_null_instead_of_raising() -> None:
    """Echo enrichment must never sink the $0 forecast step."""
    prediction, source = await main._load_todays_ml_prediction(
        "BTCUSDT", DAY, store=_StubStore([], fail=True)
    )

    assert prediction is None
    assert source is None


async def test_an_unparseable_stored_direction_yields_null() -> None:
    store = _StubStore([_row(LLM_ENGINE, "SIDEWAYS", 0.5)])

    prediction, _ = await main._load_todays_ml_prediction("BTCUSDT", DAY, store=store)

    assert prediction is None
