"""Backfill completed GA calibration runs from disk into `calibration_runs`.

Before plan 010, `engine-calibrate` wrote only file artifacts under
``outputs/calibration/<SYMBOL>_<YYYYMMDD_HHMMSS>/``. This script reads every
completed run's ``result.json`` and appends it to the DB log so the dashboard and
the daily engine-forecast flow can find calibrated thetas without the local files.

Safety properties:

* **Read-only on outputs/.** Nothing under ``outputs/calibration`` is ever written,
  moved or deleted — a calibration running right now is untouched.
* **In-progress runs are skipped.** A dir without ``result.json`` is a live or
  aborted run (the existing completeness convention) and is reported as such.
* **Idempotent.** A dir whose name already appears as a ``run_dir`` in the DB is
  skipped, so re-running the script never duplicates rows.

Usage
-----
    venv/Scripts/python.exe scripts/backfill_calibration_runs.py --dry-run
    venv/Scripts/python.exe scripts/backfill_calibration_runs.py

Exit codes: 0 = nothing failed (skips are fine), 1 = at least one write failed.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

# Allow `python scripts/backfill_calibration_runs.py` from any working directory.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

os.chdir(REPO_ROOT)

from dotenv import load_dotenv  # noqa: E402

from infra.libs.logger import get_logger  # noqa: E402

logger = get_logger("backfill_calibration")

CALIBRATION_DIR = REPO_ROOT / "outputs" / "calibration"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backfill completed outputs/calibration runs into the DB log.",
    )
    parser.add_argument(
        "--calibration-dir",
        default=str(CALIBRATION_DIR),
        help="Directory holding <SYMBOL>_<timestamp> run dirs (default: outputs/calibration)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would be persisted without writing anything",
    )
    return parser.parse_args(argv)


async def main_async(argv: list[str] | None = None) -> int:
    load_dotenv(REPO_ROOT / ".env", override=True)
    args = parse_args(argv)

    from ai.chains.calibration_persistence import (
        calibration_payload_to_record,
        persist_calibration_run,
    )
    from infra.db.store import DataStore

    root = Path(args.calibration_dir)
    if not root.is_dir():
        logger.info("no calibration directory at %s — nothing to backfill", root)
        return 0

    run_dirs = sorted(d for d in root.iterdir() if d.is_dir())
    if not run_dirs:
        logger.info("no run directories under %s — nothing to backfill", root)
        return 0

    store = None
    known_run_dirs: set[str] = set()
    if not args.dry_run:
        store = DataStore()
        await store.initialize()
        for symbol in await store.list_calibration_symbols():
            for rec in await store.fetch_all_calibrations(symbol):
                if rec.run_dir:
                    known_run_dirs.add(rec.run_dir)

    failed = 0
    for run_dir in run_dirs:
        result_path = run_dir / "result.json"
        if not result_path.exists():
            logger.info("%-32s in-progress/aborted (no result.json) — skipped", run_dir.name)
            continue
        if run_dir.name in known_run_dirs:
            logger.info("%-32s already in DB — skipped", run_dir.name)
            continue

        try:
            payload = json.loads(result_path.read_text(encoding="utf-8"))
            record = calibration_payload_to_record(payload, run_dir=run_dir.name)
        except (OSError, ValueError, KeyError) as exc:
            logger.warning("%-32s malformed result.json (%r) — skipped", run_dir.name, exc)
            continue

        if args.dry_run:
            logger.info(
                "%-32s would persist  %s  verdict=%s  best=%.4f",
                run_dir.name, record.symbol, record.verdict, record.best_fitness,
            )
            continue

        assert store is not None
        persisted = await persist_calibration_run(record, store)
        if persisted is None:
            failed += 1
            logger.error("%-32s persist FAILED", run_dir.name)
        else:
            logger.info(
                "%-32s persisted  run_id=%s  verdict=%s",
                run_dir.name, persisted.run_id, persisted.verdict,
            )

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main_async()))
