"""Daily scheduled simulation runner — grows the track record hands-free.

Runs the Phase 2 simulation chain once per symbol per day and appends the result
to the append-only ``simulation_runs`` log, so ``main.py evaluate`` has forward-
scored days to measure. Intended for Windows Task Scheduler (see ``--help``), but
written to be run by hand first so you can watch the log.

Why a script instead of a scheduled ``main.py simulation`` call
--------------------------------------------------------------
A scheduler needs three things the bare CLI does not give you:

* **Multi-symbol with error isolation.** One symbol failing (LLM timeout, price
  provider hiccup) must not stop the others — each is caught and reported.
* **A double-spend guard.** ``--skip-if-exists`` checks the log before running.
  The table is deliberately append-only, so a re-run does *not* overwrite; it
  adds a second paid row for the same day. Unattended retries would quietly
  spend money for nothing.
* **A persisted-write check.** ``persist_simulation_result`` never raises — a
  failed write warns and returns ``None``. A scheduled run that "succeeded"
  while writing nothing is the exact failure this script exists to catch, so it
  re-reads the row afterwards and reports ``ran-but-not-persisted``.

Backfilling is deliberately NOT supported here. The news agent passes only
``{target_date, asset}`` to Perplexity with no published-before filter, so
researching a past date returns articles written *after* it. That hindsight would
leak into the sentiment feature and inflate the very hit rate this product exists
to report honestly. Score days forward only.

Usage
-----
    venv/Scripts/python.exe scripts/daily_run.py --dry-run
    venv/Scripts/python.exe scripts/daily_run.py --symbols BTCUSDT
    venv/Scripts/python.exe scripts/daily_run.py --symbols BTCUSDT,ETHUSDT --skip-if-exists

Exit codes: 0 = every symbol ok or skipped, 1 = at least one failed.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
import time
from datetime import date, datetime
from pathlib import Path

# Allow `python scripts/daily_run.py` from any working directory.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Task Scheduler starts processes in C:\Windows\System32, where every relative
# path in the codebase (logs/, outputs/reports/) resolves somewhere unwritable —
# infra.libs.logger silently swallows the resulting OSError, so a scheduled run
# would lose its file log with no error. Anchor the CWD so a scheduled run and a
# manual one behave identically.
os.chdir(REPO_ROOT)

from core.config.settings import settings  # noqa: E402
from infra.db.store import DataStore  # noqa: E402
from infra.libs.logger import get_logger  # noqa: E402

# Rough per-run cost: ~11 mini-class LLM calls (9 simulation + 1 news + 1
# sentiment; news/sentiment for older days come from the DB cache). Used only for
# the --dry-run estimate, so an imprecise figure is harmless — but re-measure it
# against the provider dashboard before quoting it anywhere that matters.
ESTIMATED_USD_PER_RUN = 0.035
# Plan 014 newspaper: 1 query-gen + 6 searches + 1 distillation. Cache-first, so
# the 21:00 retry pays this only if the 18:05 attempt failed to store a paper.
ESTIMATED_USD_PER_PAPER = 0.08

logger = get_logger("daily_run")


def _attach_file_log() -> Path:
    """Send this script's output to logs/daily_run.log as well as stdout.

    The scheduler runs with no console attached, so the file is the only record.
    """
    logs_dir = REPO_ROOT / "logs"
    logs_dir.mkdir(exist_ok=True)
    path = logs_dir / "daily_run.log"
    if not any(
        isinstance(h, logging.FileHandler)
        and Path(getattr(h, "baseFilename", "")) == path
        for h in logger.handlers
    ):
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        logger.addHandler(handler)
    return path


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="daily_run",
        description="Run the daily simulation for one or more symbols and persist it.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Register with Windows Task Scheduler (PowerShell, runs 06:05 daily):\n"
            "  schtasks /Create /TN KZAI-DailySim /SC DAILY /ST 06:05 /F /TR "
            "'\"%s\" \"%s\" --skip-if-exists'\n\n"
            "Inspect / run / remove it:\n"
            "  schtasks /Query  /TN KZAI-DailySim /V /FO LIST\n"
            "  schtasks /Run    /TN KZAI-DailySim\n"
            "  schtasks /Delete /TN KZAI-DailySim /F\n\n"
            "The task only fires while the machine is awake; a missed day is a gap\n"
            "in the track record, not a corruption - the evaluator scores what exists."
            % (
                REPO_ROOT / "venv" / "Scripts" / "python.exe",
                REPO_ROOT / "scripts" / "daily_run.py",
            )
        ),
    )
    parser.add_argument(
        "--symbols",
        default=settings.default_symbol,
        help="Comma-separated Binance-style symbols (default: settings.default_symbol)",
    )
    parser.add_argument("--date", type=_parse_date, default=date.today())
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=settings.report_default_lookback_days,
        help="History window fed to the simulation context",
    )
    parser.add_argument(
        "--skip-if-exists",
        action="store_true",
        help="Skip a symbol that already has a run stored for the date. "
        "Recommended for scheduled use: the run log is append-only, so a "
        "re-run costs money and adds a duplicate rather than overwriting.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would run, and the estimated cost, without spending anything.",
    )
    parser.add_argument(
        "--no-engine",
        action="store_true",
        help="Skip the daily numeric-engine forecast step (plan 010).",
    )
    parser.add_argument(
        "--no-newspaper",
        action="store_true",
        help="Skip the daily newspaper step (plan 014). The simulation then runs "
        "with newspaper_digest null (disclosed in the run's warnings).",
    )
    parser.add_argument(
        "--engine-no-llm",
        action="store_true",
        help="Run the engine forecast without the mapper call ($0, neutral "
        "signals - expect near-NEUTRAL verdicts).",
    )
    return parser.parse_args(argv)


async def run_paper_one(
    symbol: str,
    target_date: date,
    store: DataStore,
) -> str:
    """Create (or find) the day's newspaper. Returns a status string; never raises.

    Runs BEFORE the simulation step so the chain reads the paper from the DB.
    Cache-first inside the chain makes this idempotent: the 21:00 retry finds the
    18:05 row instead of paying for six searches twice. A failure here must never
    sink the simulation — the paper is enrichment, not a dependency.
    """
    from ai.chains.daily_newspaper_chain import get_or_create_daily_newspaper

    started = time.monotonic()
    try:
        existing = await store.fetch_newspapers(symbol, target_date, target_date)
    except Exception:  # noqa: BLE001 - checked again inside the chain
        existing = []

    paper = await get_or_create_daily_newspaper(
        symbol, target_date, store, create_if_missing=True
    )
    elapsed = time.monotonic() - started
    if paper is None:
        logger.error("FAILED %s:paper %s after %.1fs - simulation will run without it",
                     symbol, target_date, elapsed)
        return "failed"
    if existing:
        logger.info("skip %s:paper %s - already stored (%d/%d sources)",
                    symbol, target_date, paper.sources_ok, paper.sources_total)
        return "skipped"
    logger.info("ok %s:paper %s in %.1fs - %d/%d sources, distilled=%s",
                symbol, target_date, elapsed, paper.sources_ok, paper.sources_total,
                "distillation_failed" not in paper.warnings)
    return "ok"


async def run_one(
    symbol: str,
    target_date: date,
    lookback_days: int,
    store: DataStore,
    skip_if_exists: bool,
) -> str:
    """Run and persist one symbol. Returns a status string; never raises."""
    from ai.chains.financial_simulation_chain import SIMULATION_ENGINE_VERSION
    from main import handle_simulation_command

    if skip_if_exists:
        # Filter by engine_version: the same day also carries the ~$0
        # `engine-numeric-v1` forecast row, and counting that as "already run"
        # would silently skip the paid LLM chain the track record is built on.
        existing = await store.fetch_simulations(symbol, target_date, target_date)
        llm_rows = [r for r in existing if r.engine_version == SIMULATION_ENGINE_VERSION]
        if llm_rows:
            logger.info(
                "skip %s %s - %d run(s) already stored",
                symbol,
                target_date,
                len(llm_rows),
            )
            return "skipped"

    started = time.monotonic()
    try:
        args = argparse.Namespace(
            symbol=symbol, date=target_date, lookback_days=lookback_days
        )
        await handle_simulation_command(args, store=store)
    except Exception as exc:  # noqa: BLE001 - one symbol must not sink the rest
        logger.error("FAILED %s %s after %.1fs: %r",
                     symbol, target_date, time.monotonic() - started, exc)
        return "failed"

    # persist_simulation_result swallows write errors by design, so confirm the
    # row actually landed rather than trusting the chain's return.
    rows = await store.fetch_simulations(symbol, target_date, target_date)
    llm_rows = [r for r in rows if r.engine_version == SIMULATION_ENGINE_VERSION]
    elapsed = time.monotonic() - started
    if not llm_rows:
        logger.error("%s %s ran (%.1fs) but nothing was persisted", symbol, target_date, elapsed)
        return "ran-but-not-persisted"

    logger.info("ok %s %s in %.1fs - %d run(s) now stored",
                symbol, target_date, elapsed, len(llm_rows))
    return "ok"


async def run_engine_one(
    symbol: str,
    target_date: date,
    store: DataStore,
    skip_if_exists: bool,
    use_mapper: bool,
) -> str:
    """Run and persist one symbol's numeric-engine forecast. Never raises.

    ~$0 (one optional ~$0.005 mapper call). Uses the latest MET calibrated theta
    from `calibration_runs` when one exists; the CLI handler records the theta
    source honestly either way.
    """
    from ai.chains.engine_forecast_chain import ENGINE_FORECAST_VERSION
    from main import handle_engine_forecast_command

    if skip_if_exists:
        existing = await store.fetch_simulations(symbol, target_date, target_date)
        engine_rows = [r for r in existing if r.engine_version == ENGINE_FORECAST_VERSION]
        if engine_rows:
            logger.info("skip %s:engine %s - %d forecast(s) already stored",
                        symbol, target_date, len(engine_rows))
            return "skipped"

    started = time.monotonic()
    try:
        args = argparse.Namespace(
            symbol=symbol,
            window=400,
            source="db",
            provider_order=None,
            replications=64,
            steps=30,
            no_llm=not use_mapper,
            params_file=None,
            no_persist=False,
            json_out=None,
        )
        await handle_engine_forecast_command(args, store=store)
    except Exception as exc:  # noqa: BLE001 - the engine step must not sink the run
        logger.error("FAILED %s:engine %s after %.1fs: %r",
                     symbol, target_date, time.monotonic() - started, exc)
        return "failed"

    # persist_engine_forecast swallows write errors by design — confirm the row.
    rows = await store.fetch_simulations(symbol, target_date, target_date)
    engine_rows = [r for r in rows if r.engine_version == ENGINE_FORECAST_VERSION]
    elapsed = time.monotonic() - started
    if not engine_rows:
        logger.error("%s:engine %s ran (%.1fs) but nothing was persisted",
                     symbol, target_date, elapsed)
        return "ran-but-not-persisted"

    logger.info("ok %s:engine %s in %.1fs - %d forecast(s) now stored",
                symbol, target_date, elapsed, len(engine_rows))
    return "ok"


async def main_async(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env", override=True)

    args = parse_args(argv)
    log_path = _attach_file_log()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]

    logger.info("daily_run start date=%s symbols=%s lookback=%d log=%s",
                args.date, ",".join(symbols), args.lookback_days, log_path)

    engine_enabled = not args.no_engine and args.date == date.today()
    if not args.no_engine and args.date != date.today():
        logger.info(
            "engine forecast step skipped: it forecasts from today's data only "
            "(--date is %s)", args.date,
        )

    # Papers are forward-only (they search the live web — a backdated paper is
    # hindsight); past dates simulate from whatever paper was stored on the day.
    paper_enabled = not args.no_newspaper and args.date == date.today()
    if not args.no_newspaper and args.date != date.today():
        logger.info(
            "newspaper step skipped: papers are created forward-only (--date is %s)",
            args.date,
        )

    if args.dry_run:
        engine_note = (
            " + engine forecast (~$0.005/symbol with mapper, $0 with --engine-no-llm)"
            if engine_enabled
            else ""
        )
        paper_note = (
            " + newspaper (~$%.2f/symbol unless already stored)" % ESTIMATED_USD_PER_PAPER
            if paper_enabled
            else ""
        )
        logger.info(
            "DRY RUN - would run %d symbol(s), est. $%.2f total (~$%.3f each)%s%s. "
            "Nothing was called.",
            len(symbols), len(symbols) * ESTIMATED_USD_PER_RUN, ESTIMATED_USD_PER_RUN,
            paper_note, engine_note,
        )
        return 0

    store = DataStore()
    await store.initialize()

    results: dict[str, str] = {}
    for symbol in symbols:
        # Paper first: the simulation step reads it from the DB (cache-first).
        if paper_enabled:
            results[f"{symbol}:paper"] = await run_paper_one(symbol, args.date, store)
        results[symbol] = await run_one(
            symbol, args.date, args.lookback_days, store, args.skip_if_exists
        )
        if engine_enabled:
            results[f"{symbol}:engine"] = await run_engine_one(
                symbol,
                args.date,
                store,
                args.skip_if_exists,
                use_mapper=not args.engine_no_llm,
            )

    # Engine-forecast entries are ~$0; only LLM-chain runs count toward spend.
    ran = sum(1 for s, v in results.items() if v == "ok" and not s.endswith(":engine"))
    bad = [s for s, v in results.items() if v not in ("ok", "skipped")]
    logger.info(
        "daily_run done - %s | ran=%d est. spend $%.2f",
        ", ".join(f"{s}={v}" for s, v in results.items()),
        ran,
        ran * ESTIMATED_USD_PER_RUN,
    )
    if bad:
        logger.error("daily_run exiting 1 - problem symbols: %s", ", ".join(bad))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main_async()))
