"""Unit tests for `ai/chains/calibration_persistence.py` — pure mapping + persist guard.

Zero DB, zero LLM: the mapping is exercised on a hand-built `result.json`-shaped
dict, and the persist contract on a fake store. The MET/NOT-MET verdict is carried
as data — nothing here asserts which one is "right".
"""
from __future__ import annotations

from datetime import date, datetime

import pytest

from ai.chains.calibration_persistence import (
    CALIBRATOR_VERSION,
    calibration_payload_to_record,
    persist_calibration_run,
)
from ai.engine import EngineParams


def _payload(**overrides) -> dict:
    base = {
        "symbol": "BTCUSDT",
        "source": "binance",
        "generated_at": "2026-07-25T00:44:36.056915",
        "window": 550,
        "holdout": 150,
        "closes_loaded": 638,
        "elapsed_seconds": 1.52,
        "config": {"population_size": 8, "generations": 3},
        "ga_seed": 42,
        "engine_seed": 10_000,
        "best_fitness": 0.8073,
        "default_fitness": 2.5416,
        "best_params": EngineParams().model_dump(),
        "gene_deltas": [],
        "walk_forward": {
            "holdout_seed_base": 20_000,
            "calibrated_in_sample": {"fitness": 0.8073},
            "default_in_sample": {"fitness": 2.5416},
            "calibrated_out_of_sample": {"fitness": 2.5391},
            "default_out_of_sample": {"fitness": 6.1532},
            "beats_default_out_of_sample": True,
        },
        "verdict": "MET",
    }
    base.update(overrides)
    return base


# ── calibration_payload_to_record ────────────────────────────────────────────

def test_payload_maps_to_record_field_by_field() -> None:
    payload = _payload()
    record = calibration_payload_to_record(payload, run_dir="BTCUSDT_20260725_004436")

    assert record.symbol == "BTCUSDT"
    assert record.calibration_date == date(2026, 7, 25)
    assert record.generated_at == datetime(2026, 7, 25, 0, 44, 36, 56915)
    assert record.calibrator_version == CALIBRATOR_VERSION
    assert record.source == "binance"
    assert record.window == 550
    assert record.holdout == 150
    assert record.closes_loaded == 638
    assert record.ga_seed == 42
    assert record.engine_seed == 10_000
    assert record.best_fitness == pytest.approx(0.8073)
    assert record.default_fitness == pytest.approx(2.5416)
    assert record.calibrated_oos_fitness == pytest.approx(2.5391)
    assert record.default_oos_fitness == pytest.approx(6.1532)
    assert record.verdict == "MET"
    assert record.run_dir == "BTCUSDT_20260725_004436"
    # The stored theta must revalidate through the pinned chromosome contract.
    assert EngineParams.model_validate(record.best_params) == EngineParams()
    # The full payload rides along losslessly.
    assert record.payload == payload


def test_not_met_verdict_is_stored_as_data() -> None:
    record = calibration_payload_to_record(
        _payload(verdict="NOT MET"), run_dir=None
    )
    assert record.verdict == "NOT MET"
    assert record.run_dir is None


def test_two_records_from_the_same_payload_get_distinct_run_ids() -> None:
    payload = _payload()
    a = calibration_payload_to_record(payload, run_dir="x")
    b = calibration_payload_to_record(payload, run_dir="x")
    assert a.run_id != b.run_id


def test_malformed_payload_raises_key_error() -> None:
    payload = _payload()
    del payload["walk_forward"]
    with pytest.raises(KeyError):
        calibration_payload_to_record(payload, run_dir=None)


# ── persist guard ────────────────────────────────────────────────────────────

class _FakeStore:
    """Minimal IDataStore stand-in: records what was written, or explodes."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.written: list = []

    async def upsert_calibrations(self, records) -> None:
        if self.fail:
            raise RuntimeError("connection refused")
        self.written.extend(records)


@pytest.mark.asyncio
async def test_persist_writes_the_record_and_returns_it() -> None:
    store = _FakeStore()
    record = calibration_payload_to_record(_payload(), run_dir="x")
    persisted = await persist_calibration_run(record, store)

    assert persisted is not None
    assert len(store.written) == 1
    assert store.written[0].run_id == record.run_id


@pytest.mark.asyncio
async def test_persist_failure_returns_none_instead_of_raising() -> None:
    """The artifacts are already on disk — a dead database must not crash the run."""
    record = calibration_payload_to_record(_payload(), run_dir="x")
    persisted = await persist_calibration_run(record, _FakeStore(fail=True))
    assert persisted is None
