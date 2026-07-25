"""Persistence record for one GA calibration run — an append-only calibration log.

Mirrors ``simulation_record.py``: every ``engine-calibrate`` execution produces a new
``run_id``; re-running never overwrites what was written before. A calibration verdict
(MET / NOT MET) is published either way — history being immutable is what makes the
verdict trustworthy.

The extracted scalar columns are what "latest MET θ" queries and the GA dashboard
filter and aggregate on without unpacking JSONB. ``best_params`` holds the calibrated
θ as a plain dict (an ``EngineParams`` dump — the 29-gene chromosome contract lives in
``ai/engine/parameters.py``, never as named columns here). ``payload`` holds the full
``result.json`` content so nothing is lost. ``core`` may not import ``ai``, so both are
typed as plain dicts — only the caller knows where they came from.
"""
from __future__ import annotations

from datetime import date, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class CalibrationRunRecord(BaseModel):
    """One GA calibration run, flattened for storage."""

    run_id: UUID = Field(default_factory=uuid4)
    symbol: str
    calibration_date: date
    generated_at: datetime
    # Bumped whenever the GA operators, fitness or walk-forward gate change:
    # runs from different calibrator versions are not comparable.
    calibrator_version: str

    # ── Run setup ────────────────────────────────────────────────────────────
    source: str
    window: int
    holdout: int
    closes_loaded: int
    elapsed_seconds: float
    ga_seed: int
    engine_seed: int

    # ── Fitness scalars (lower is better) ────────────────────────────────────
    best_fitness: float
    default_fitness: float
    calibrated_oos_fitness: float
    default_oos_fitness: float

    # "MET" / "NOT MET" — stored as data, published either way, never asserted.
    verdict: str

    # outputs/calibration/<run_dir> directory name: the file<->DB join key.
    run_dir: str | None = None

    # Calibrated θ: EngineParams.model_dump() — the chromosome stays JSON.
    best_params: dict = Field(default_factory=dict)

    # Full result.json content (config, gene deltas, walk-forward report, ...).
    payload: dict = Field(default_factory=dict)
