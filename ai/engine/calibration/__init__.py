"""M3 GA calibration subpackage (plan 009). Pure numpy, zero LLM, zero I/O.

Deliberately NOT re-exported from ``ai.engine`` — the M2 surface stays frozen;
import from ``ai.engine.calibration`` directly.
"""
from __future__ import annotations

from ai.engine.calibration.genetic_calibrator import (
    HOLDOUT_SEED_OFFSET,
    MIN_CALIBRATION_WINDOW,
    MIN_HOLDOUT_WINDOW,
    CalibrationResult,
    GAConfig,
    GeneDelta,
    GenerationRecord,
    ThetaEvaluation,
    WalkForwardReport,
    calibrate,
    evaluate_theta,
    gene_deltas,
    split_windows,
    walk_forward_check,
)

__all__ = [
    "HOLDOUT_SEED_OFFSET",
    "MIN_CALIBRATION_WINDOW",
    "MIN_HOLDOUT_WINDOW",
    "CalibrationResult",
    "GAConfig",
    "GeneDelta",
    "GenerationRecord",
    "ThetaEvaluation",
    "WalkForwardReport",
    "calibrate",
    "evaluate_theta",
    "gene_deltas",
    "split_windows",
    "walk_forward_check",
]
