"""Persist GA calibration results into the append-only `calibration_runs` log.

The calibration package (`ai/engine/calibration/`) does zero I/O — all writing lives
at the caller (plan 009 §2). This module is that caller's persistence half: it maps
the `result.json`-shaped payload dict (built in `main.py handle_engine_calibrate_command`
and re-read by the backfill script) into a `CalibrationRunRecord` and writes it via
the DataStore. Taking the *payload dict* rather than a `CalibrationResult` is
deliberate: the DTO lacks symbol/timestamp/window metadata, and the backfill only has
files — deriving the DB row from the same dict the file writer uses means file and DB
can never disagree.
"""
from __future__ import annotations

from datetime import datetime

from core.domain.calibration_record import CalibrationRunRecord
from core.domain.repositories import IDataStore
from infra.libs.logger import get_logger

logger = get_logger("ai.chains.calibration_persistence")

# Bump whenever the GA operators, fitness weights or walk-forward gate change:
# runs from different calibrator versions are not comparable.
CALIBRATOR_VERSION = "ga-calibrator-009"


def calibration_payload_to_record(
    payload: dict,
    *,
    run_dir: str | None,
) -> CalibrationRunRecord:
    """Map a `result.json`-shaped dict to a `CalibrationRunRecord`. Pure, no I/O.

    Raises `KeyError` / `ValueError` on a malformed payload — the caller decides
    whether that is fatal (backfill skips the dir) or impossible (the CLI just
    built the dict itself).
    """
    generated_at = datetime.fromisoformat(payload["generated_at"])
    walk_forward = payload["walk_forward"]
    return CalibrationRunRecord(
        symbol=payload["symbol"],
        calibration_date=generated_at.date(),
        generated_at=generated_at,
        calibrator_version=CALIBRATOR_VERSION,
        source=payload["source"],
        window=payload["window"],
        holdout=payload["holdout"],
        closes_loaded=payload["closes_loaded"],
        elapsed_seconds=payload["elapsed_seconds"],
        ga_seed=payload["ga_seed"],
        engine_seed=payload["engine_seed"],
        best_fitness=payload["best_fitness"],
        default_fitness=payload["default_fitness"],
        calibrated_oos_fitness=walk_forward["calibrated_out_of_sample"]["fitness"],
        default_oos_fitness=walk_forward["default_out_of_sample"]["fitness"],
        verdict=payload["verdict"],
        run_dir=run_dir,
        best_params=payload["best_params"],
        payload=payload,
    )


async def persist_calibration_run(
    record: CalibrationRunRecord,
    store: IDataStore,
) -> CalibrationRunRecord | None:
    """Write the record; on failure warn and return None, never raise.

    A calibration run is minutes of compute whose artifacts are already safe on
    disk — a DB outage must not turn a finished run into a crash.
    """
    try:
        await store.upsert_calibrations([record])
    except Exception as exc:
        logger.warning(
            "calibration_persist_failed symbol=%s run_dir=%s: %r — result not stored",
            record.symbol,
            record.run_dir,
            exc,
        )
        return None
    logger.info(
        "calibration_persisted symbol=%s run_id=%s verdict=%s run_dir=%s",
        record.symbol,
        record.run_id,
        record.verdict,
        record.run_dir,
    )
    return record
