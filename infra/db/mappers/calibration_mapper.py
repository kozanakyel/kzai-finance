"""Domain ↔ ORM mapping for CalibrationRunRecord / CalibrationORM."""
from __future__ import annotations

from core.domain.calibration_record import CalibrationRunRecord
from infra.db.models import CalibrationORM


def orm_to_domain(row: CalibrationORM) -> CalibrationRunRecord:
    return CalibrationRunRecord(
        run_id=row.run_id,
        symbol=row.symbol,
        calibration_date=row.calibration_date,
        generated_at=row.generated_at,
        calibrator_version=row.calibrator_version,
        source=row.source,
        window=row.window,
        holdout=row.holdout,
        closes_loaded=row.closes_loaded,
        elapsed_seconds=row.elapsed_seconds,
        ga_seed=row.ga_seed,
        engine_seed=row.engine_seed,
        best_fitness=row.best_fitness,
        default_fitness=row.default_fitness,
        calibrated_oos_fitness=row.calibrated_oos_fitness,
        default_oos_fitness=row.default_oos_fitness,
        verdict=row.verdict,
        run_dir=row.run_dir,
        best_params=row.best_params or {},
        payload=row.payload or {},
    )


def domain_to_orm_dict(record: CalibrationRunRecord) -> dict:
    """Flatten for insert. The symbol lives on the record, unlike the other mappers."""
    return {
        "run_id": record.run_id,
        "symbol": record.symbol,
        "calibration_date": record.calibration_date,
        "generated_at": record.generated_at,
        "calibrator_version": record.calibrator_version,
        "source": record.source,
        "window": record.window,
        "holdout": record.holdout,
        "closes_loaded": record.closes_loaded,
        "elapsed_seconds": record.elapsed_seconds,
        "ga_seed": record.ga_seed,
        "engine_seed": record.engine_seed,
        "best_fitness": record.best_fitness,
        "default_fitness": record.default_fitness,
        "calibrated_oos_fitness": record.calibrated_oos_fitness,
        "default_oos_fitness": record.default_oos_fitness,
        "verdict": record.verdict,
        "run_dir": record.run_dir,
        "best_params": record.best_params,
        "payload": record.payload,
    }
