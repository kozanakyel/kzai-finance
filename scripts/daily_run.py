"""Daily scheduled runner — paper, sentiment, then the ledgered crowd.

    newspaper (cache-first, forward-only) -> sentiment (5 scores from the digest)
    -> crowd day (36 personas, ledger, append) -> anchor (fingerprint, chain, timestamp)

Since 2026-09-17 this is the only daily pipeline. The six-archetype simulation
(`main.py simulation`, `simulation_runs`) stopped being scheduled on that date:
its verdict was a deterministic function of "did the crowd sell today?" (the
2026-09-17 audit; see the v1 post-mortem under docs/paper/). The command and its
record still exist for the historical evaluator; they are simply no longer run.

Why a script instead of a scheduled ``main.py crowd`` call
---------------------------------------------------------
* **Multi-symbol with error isolation.** One symbol failing must not stop the others.
* **A double-spend guard.** ``--skip-if-exists`` checks the crowd log before running.
  `crowd_runs` is append-only, so a re-run adds a second paid row for the day
  rather than overwriting it.
* **A persisted-write check.** The chain never raises on a failed write; it returns
  the record with a ``NOT STORED`` warning. A scheduled run that "succeeded" while
  writing nothing is exactly the failure this script exists to catch.

The day boundary is the daily bar's close, 00:00 UTC (03:00 Istanbul): the run
targets the day that just closed (``app/market/calendar.py::settled_day``) and
refuses a day that is still open. Since 2026-09-30 GitHub Actions runs it at 03:17
and 04:17 Istanbul, so the crowd prices the settled close, not an intraday bar.

Papers are created forward-only (for the day that just closed, never older): a
backdated search is hindsight. An older ``--date`` replays from the paper stored for
that day and is labelled ``mode = replay`` by the chain.

Usage
-----
    venv/Scripts/python.exe scripts/daily_run.py --dry-run
    venv/Scripts/python.exe scripts/daily_run.py --skip-if-exists
    venv/Scripts/python.exe scripts/daily_run.py --symbols BTCUSDT,ETHUSDT --skip-if-exists

Exit codes: 0 = every step ok or skipped, 1 = at least one failed.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

# Allow `python scripts/daily_run.py` from any working directory.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Task Scheduler starts processes in C:\Windows\System32, where every relative
# path in the codebase (logs/) resolves somewhere unwritable —
# app.shared.logger silently swallows the resulting OSError, so a scheduled run
# would lose its file log with no error. Anchor the CWD so a scheduled run and a
# manual one behave identically.
os.chdir(REPO_ROOT)

from app.config.settings import settings  # noqa: E402
from app.crowd.config import DEFAULT_POPULATION_ID  # noqa: E402
from app.infra.db.store import DataStore  # noqa: E402
from app.infra.services.tracing import (  # noqa: E402
    drop_store,
    flush,
    get_current_run_tree,
    trace_attributes,
    traceable,
)
from app.market.assets import get_asset  # noqa: E402
from app.shared.logger import get_logger  # noqa: E402

# Measured 2026-09-17 over 15 clean replay days: 36 persona calls on the mixed
# pool (gpt-5-mini/nano at low effort, gpt-oss-120b/20b) cost $0.023-0.027/day.
ESTIMATED_USD_PER_CROWD_DAY = 0.026
# Newspaper: 1 query-gen + 6 searches + 1 distillation, plus the sentiment
# score. Cache-first, so a retry pays this only if the first attempt stored nothing.
ESTIMATED_USD_PER_PAPER = 0.08
# Closes refreshed each run: enough for RSI(14), the 30-day vol regime and 7-day change.
PRICE_WINDOW_DAYS = 45

logger = get_logger("daily_run")


def _attach_file_log() -> Path:
    """Send this script's output to logs/daily_run.log as well as stdout."""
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
        description="Create the day's newspaper and run the ledgered crowd for one or more symbols.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Scheduled by .github/workflows/daily-crowd.yml at 00:17 and 01:17 UTC\n"
            "(03:17 / 04:17 Istanbul), right after the daily bar closes. Run by hand:\n"
            "  gh workflow run daily-crowd --ref main -f date=YYYY-MM-DD\n\n"
            "A missed day is a gap in the record, not a corruption - the evaluator\n"
            "scores what exists."
        ),
    )
    parser.add_argument(
        "--symbols",
        default=",".join(settings.crowd_symbols),
        help="Comma-separated Binance-style symbols (default: settings.crowd_symbols)",
    )
    parser.add_argument(
        "--date", type=_parse_date, default=None,
        help="Defaults to the day that just closed (the daily bar closes 00:00 UTC). "
        "A day still open is refused.",
    )
    parser.add_argument(
        "--population",
        default=DEFAULT_POPULATION_ID,
        help="Crowd population id; minted on first use (default: %(default)s)",
    )
    parser.add_argument("--seed", type=int, default=42, help="Population seed if it has to be minted")
    parser.add_argument(
        "--skip-if-exists",
        action="store_true",
        help="Skip a symbol that already has a crowd run stored for the date. "
        "Recommended for scheduled use: the crowd log is append-only, so a "
        "re-run costs money and adds a duplicate rather than overwriting.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would run, and the estimated cost, without spending anything.",
    )
    parser.add_argument(
        "--no-mail",
        action="store_true",
        help="Do not send the daily result email (sent once per flow when a crowd day was "
        "produced or a step failed; needs RESEND_API_KEY and DAILY_MAIL_TO).",
    )
    parser.add_argument(
        "--no-newspaper",
        action="store_true",
        help="Skip the daily newspaper step. Every persona then reads my_pages = null "
        "(disclosed in the run's warnings).",
    )
    return parser.parse_args(argv)


@traceable(run_type="chain", name="newspaper", tags=["daily_run"], process_inputs=drop_store)
async def run_paper_one(symbol: str, target_date: date, store: DataStore) -> str:
    """Create (or find) the day's newspaper. Returns a status string; never raises.

    Runs BEFORE the crowd so the chain reads the paper from the DB. Cache-first
    makes this idempotent. A failure here must never sink the crowd — the paper
    is enrichment, not a dependency.
    """
    from app.market.newspaper.daily_newspaper_chain import get_or_create_daily_newspaper

    started = time.monotonic()
    try:
        existing = await store.fetch_newspapers(symbol, target_date, target_date, editions=False)
    except Exception:  # noqa: BLE001 - checked again inside the chain
        existing = []

    paper = await get_or_create_daily_newspaper(
        symbol, target_date, store, create_if_missing=True
    )
    elapsed = time.monotonic() - started
    if paper is None:
        logger.error("FAILED %s:paper %s after %.1fs - crowd will run without it",
                     symbol, target_date, elapsed)
        return "failed"
    if existing:
        logger.info("skip %s:paper %s - already stored (%d/%d sources)",
                    symbol, target_date, paper.sources_ok, paper.sources_total)
        return "skipped"
    logger.info("ok %s:paper %s in %.1fs - %d/%d sources (global edition + desk), written=%s",
                symbol, target_date, elapsed, paper.sources_ok, paper.sources_total,
                "distillation_failed" not in paper.warnings)
    return "ok"


@traceable(run_type="chain", name="headlines", tags=["daily_run"], process_inputs=drop_store)
async def run_headlines_one(symbol: str, target_date: date, store: DataStore) -> str:
    """Front-page headlines for the stored global edition and the coin's desk. Never raises.

    Presentation only and after the paper is stored: nobody in the crowd reads them. Its
    status is logged, not mailed, so a failure here never turns the day's mail into FAILED;
    the paper and the run publish either way."""
    from app.market.newspaper.headlines import headline_edition
    from app.market.newspaper.sections import GLOBAL_SYMBOL

    statuses = []
    for edition in (GLOBAL_SYMBOL, symbol):
        try:
            status, batch = await headline_edition(store, edition, target_date)
        except Exception as exc:  # noqa: BLE001 - belt and braces; headline_edition never raises
            status, batch = "failed", None
            logger.warning("headlines %s %s failed: %r", edition, target_date, exc)
        cost = batch.cost_usd if batch else 0.0
        logger.info("%s %s:headlines %s %s ($%.4f)", status, symbol, edition, target_date, cost)
        statuses.append(status)
    return "failed" if "failed" in statuses else ("ok" if "ok" in statuses else statuses[-1])


@traceable(run_type="chain", name="prices", tags=["daily_run"], process_inputs=drop_store)
async def run_prices_one(symbol: str, target_date: date, store: DataStore) -> str:
    """Refresh the price window through ``target_date``. Never raises.

    The retired analysis chain used to do this; without it the crowd finds no
    close for today and cannot run. Tiingo leads, Yahoo is the last of five
    rungs (settings.price_provider_order). A stored day is never rewritten; the day that just closed is
    stored only when a rung has it whole. The serving
    provider is logged here and on the ``prices`` span (``price_provider``).
    """
    from app.market.prices.price_agent import PriceAgent

    started = time.monotonic()
    agent = PriceAgent(store=store)
    try:
        prices = await agent.fetch_and_process(
            days=PRICE_WINDOW_DAYS, symbol=symbol, end_date=target_date
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("FAILED %s:prices %s: %r", symbol, target_date, exc)
        return "failed"
    have_today = any(p.date == target_date for p in prices)
    logger.info("%s %s:prices %s in %.1fs - %d bars, today=%s, served_by=%s", "ok" if have_today else "WARN",
                symbol, target_date, time.monotonic() - started, len(prices), have_today, agent.last_provider)
    return "ok" if have_today else "failed"


@traceable(run_type="chain", name="sentiment", tags=["daily_run"], process_inputs=drop_store)
async def run_sentiment_one(symbol: str, target_date: date, store: DataStore) -> str:
    """Score the day's five sentiment fields from the stored paper. Never raises.

    This step used to live inside the retired analysis chain, so the first
    crowd-only runner silently stopped writing `sentiments` (2026-09-16 and
    09-17 had papers but no scores). Cache-first: a stored row is reused.
    """
    from app.market.models import NewsItem
    from app.market.sentiment.sentiment_agent import SentimentAgent

    try:
        cached = await store.fetch_sentiments(symbol, target_date, target_date)
        if cached:
            logger.info("skip %s:sentiment %s - already stored", symbol, target_date)
            return "skipped"
        papers = await store.fetch_newspapers(symbol, target_date, target_date)
        if not papers:
            logger.warning("%s:sentiment %s - no paper stored, nothing to score", symbol, target_date)
            return "skipped"
        sections = [f"{theme.upper()} | {text}" for theme, text in papers[-1].digest.items() if text]
        if not sections:
            logger.warning("%s:sentiment %s - paper has no distilled sections", symbol, target_date)
            return "skipped"
        started = time.monotonic()
        rows = await SentimentAgent(store=store).analyze_all(
            [NewsItem(date=target_date, content="\n".join(sections))], symbol=symbol
        )
        if not rows:
            return "failed"
        logger.info("ok %s:sentiment %s in %.1fs - overall=%.2f", symbol, target_date,
                    time.monotonic() - started, rows[-1].overall_sentiment)
        return "ok"
    except Exception as exc:  # noqa: BLE001 - sentiment is enrichment, not a dependency
        logger.error("FAILED %s:sentiment %s: %r", symbol, target_date, exc)
        return "failed"


@traceable(run_type="chain", name="crowd", tags=["daily_run"], process_inputs=drop_store)
async def run_crowd_one(
    symbol: str,
    target_date: date,
    store: DataStore,
    population_id: str,
    seed: int,
    skip_if_exists: bool,
) -> str:
    """Run and persist the crowd for one day. Returns a status string; never raises."""
    from app.crowd.chain import run_crowd_day

    if skip_if_exists:
        existing = await store.fetch_crowd_runs(population_id, symbol, target_date, target_date)
        if existing:
            logger.info("skip %s:crowd %s - %d run(s) already stored",
                        symbol, target_date, len(existing))
            return "skipped"

    started = time.monotonic()
    try:
        record = await run_crowd_day(
            symbol, target_date, store, population_id=population_id, seed=seed
        )
    except Exception as exc:  # noqa: BLE001 - one symbol must not sink the rest
        logger.error("FAILED %s:crowd %s after %.1fs: %r",
                     symbol, target_date, time.monotonic() - started, exc)
        return "failed"
    elapsed = time.monotonic() - started
    if record is None:
        logger.error("%s:crowd %s has no stored close - nothing ran", symbol, target_date)
        return "failed"
    if any(w.startswith("NOT STORED") for w in record.warnings):
        logger.error("%s:crowd %s ran (%.1fs) but nothing was persisted", symbol, target_date, elapsed)
        return "ran-but-not-persisted"
    if record.n_fallback:
        logger.warning("%s:crowd %s - %d of %d persona calls fell back to HOLD",
                       symbol, target_date, record.n_fallback, record.n_personas)
    logger.info(
        "ok %s:crowd %s (%s) in %.1fs - verdict=%s net=$%.0f gross=$%.0f B/S/H=%d/%d/%d cost=$%.4f",
        symbol, target_date, record.mode, elapsed, record.verdict, record.net_flow_usd,
        record.gross_flow_usd, record.heads_buy, record.heads_sell, record.heads_hold,
        record.cost_usd,
    )
    return "ok"


@traceable(run_type="chain", name="anchor", tags=["daily_run"], process_inputs=drop_store)
async def run_anchor_one(symbol: str, target_date: date, store: DataStore, population_id: str) -> str:
    """Fingerprint the stored day, chain it and timestamp the root on Bitcoin. Never raises.

    Tamper evidence, written after the day is stored and before the next close is known.
    It changes nothing the crowd or the mail reads: its status is logged, not mailed, and
    is not part of the exit code. Idempotent, so the 01:17 retry finds the row; a night
    it fails on is caught up by the next run (``app/anchors/service.py``).
    """
    from app.anchors.service import anchor_day

    try:
        written = await anchor_day(store, symbol, population_id, target_date)
    except Exception as exc:  # noqa: BLE001 - the day is stored; the next run anchors it
        logger.warning("anchor %s %s failed, the day stays stored and the next run anchors it: %r",
                       symbol, target_date, exc)
        return "failed"
    if not written:
        logger.info("skip %s:anchor %s - already anchored", symbol, target_date)
        return "skipped"
    logger.info("ok %s:anchor %s - %d row(s), root=%s, proof=%s", symbol, target_date, len(written),
                written[-1].root, "pending" if written[-1].ots_proof else "none yet (no calendar answered)")
    return "ok"


def _trigger() -> str:
    return "github-actions" if os.getenv("GITHUB_ACTIONS") == "true" else "local"


@traceable(run_type="chain", name="daily_run", tags=["daily_run"], process_inputs=drop_store)
async def run_symbol_one(
    symbol: str,
    target_date: date,
    store: DataStore,
    population_id: str,
    seed: int,
    skip_if_exists: bool,
    paper_enabled: bool,
) -> dict[str, str]:
    """All four steps for one symbol-day under a single trace.

    The root is one Langfuse trace (in the day's session, with the two wake-ups); prices / newspaper /
    sentiment / crowd hang under it, and the crowd step carries the 36 persona
    calls and the analyst note. Returns the per-step status map.
    """
    span = get_current_run_tree()
    if span is not None:
        span.add_metadata({"symbol": symbol, "date": target_date.isoformat(),
                           "population": population_id, "trigger": _trigger()})
        span.add_tags([_trigger(), symbol])
    results: dict[str, str] = {}
    results["prices"] = await run_prices_one(symbol, target_date, store)
    headlines = None
    if paper_enabled:
        results["paper"] = await run_paper_one(symbol, target_date, store)
        # Headlines are written from the stored paper beside sentiment and the crowd; they
        # change nothing either reads, and their status stays out of the mailed results.
        headlines = asyncio.create_task(run_headlines_one(symbol, target_date, store))
    # Sentiment is scored from the stored paper, so it may run for past dates too.
    results["sentiment"] = await run_sentiment_one(symbol, target_date, store)
    results["crowd"] = await run_crowd_one(
        symbol, target_date, store, population_id, seed, skip_if_exists
    )
    # The day is stored (or was found stored): anchor it. Like the headlines, its status
    # stays out of the mailed results, so it can never turn the day into a failure.
    if results["crowd"] in ("ok", "skipped"):
        await run_anchor_one(symbol, target_date, store, population_id)
    if headlines is not None:
        await headlines
    return results


async def mail_results(
    symbols: list[str], target_date: date, population_id: str, results: dict[str, str], store: DataStore
) -> None:
    """One email per symbol at the end of the flow. Never raises, never changes the exit code.

    Quiet when nothing new happened (the 04:17 retry finding the day stored):
    see ``app/infra/mail/daily_mail.py::should_send``.
    """
    from app.infra.mail.daily_mail import (
        compose_daily_mail,
        send_daily_mail,
        should_send,
    )

    for symbol in symbols:
        mine = {k: v for k, v in results.items() if k.startswith(f"{symbol}:")}
        if not should_send(mine):
            logger.info("daily_mail skipped for %s - nothing new and nothing failed", symbol)
            continue
        try:
            runs = await store.fetch_crowd_runs(population_id, symbol, target_date, target_date)
            record = max(runs, key=lambda r: r.generated_at) if runs else None
        except Exception as exc:  # noqa: BLE001 - still send the failure mail
            logger.error("daily_mail could not load the crowd run for %s: %r", symbol, exc)
            record = None
        audit = None
        if record is not None:
            try:   # a missing audit prints "not computed"
                audits = await store.fetch_crowd_run_audits(population_id, symbol, target_date, target_date)
                mine_audits = [a for a in audits if a.run_id == record.run_id]
                audit = max(mine_audits, key=lambda a: a.computed_at) if mine_audits else None
            except Exception as exc:  # noqa: BLE001
                logger.warning("daily_mail could not load the run audit for %s: %r", symbol, exc)
        day_records, history = None, None
        if record is not None:
            try:   # every person's dot and the last 14 verdicts; without them the HTML is simpler, never missing
                day_records = await store.fetch_persona_days(record.run_id)
                recent = await store.fetch_crowd_runs(population_id, symbol, target_date - timedelta(days=20), target_date)
                latest = {r.simulation_date: r for r in sorted(recent, key=lambda r: r.generated_at)}
                history = [latest[d] for d in sorted(latest)][-14:]
            except Exception as exc:  # noqa: BLE001
                logger.warning("daily_mail could not load the people or the history for %s: %r", symbol, exc)
        try:
            content = compose_daily_mail(target_date, symbol, mine, record, audit, day_records=day_records, history=history)
        except Exception as exc:  # noqa: BLE001
            logger.error("daily_mail compose FAILED for %s: %r", symbol, exc)
            continue
        await send_daily_mail(content)


async def main_async(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env", override=True)

    from app.market.calendar import settled_day

    args = parse_args(argv)
    live_day = settled_day()
    if args.date is None:
        args.date = live_day
    log_path = _attach_file_log()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]

    logger.info("daily_run start date=%s symbols=%s population=%s log=%s",
                args.date, ",".join(symbols), args.population, log_path)

    # A day still open would be priced from an intraday bar that later changes.
    if args.date > live_day:
        logger.error("daily_run refused: %s has not closed yet (daily bars close 00:00 UTC; "
                     "the latest closed day is %s)", args.date, live_day)
        return 1

    # Papers are forward-only (they search the live web — a backdated paper is
    # hindsight); older dates replay from whatever paper was stored for the day.
    paper_enabled = not args.no_newspaper and args.date == live_day
    if not args.no_newspaper and args.date != live_day:
        logger.info("newspaper step skipped: papers are created forward-only (--date is %s)",
                    args.date)

    if args.dry_run:
        paper_note = (
            " + newspaper (~$%.2f/symbol unless already stored)" % ESTIMATED_USD_PER_PAPER
            if paper_enabled
            else ""
        )
        logger.info(
            "DRY RUN - would run the crowd for %d symbol(s), est. $%.3f total (~$%.3f each)%s. "
            "Nothing was called.",
            len(symbols), len(symbols) * ESTIMATED_USD_PER_CROWD_DAY,
            ESTIMATED_USD_PER_CROWD_DAY, paper_note,
        )
        return 0

    store = DataStore()
    await store.initialize()

    results: dict[str, str] = {}
    for symbol in symbols:
        # One coin failing never stops the next: every step already catches its own errors,
        # and an unknown symbol or anything else unexpected is this symbol's failure only.
        try:
            get_asset(symbol)
            with trace_attributes(session_id=f"{symbol} {args.date.isoformat()}",
                                  tags=["daily_run", symbol, _trigger()]):
                per_step = await run_symbol_one(
                    symbol, args.date, store, args.population, args.seed, args.skip_if_exists, paper_enabled
                )
        except Exception as exc:  # noqa: BLE001
            logger.error("FAILED %s %s: %r", symbol, args.date, exc)
            per_step = {"symbol": "failed"}
        results.update({f"{symbol}:{step}": status for step, status in per_step.items()})
        logger.info("symbol_done %s %s %s", symbol, args.date, ", ".join(f"{k}={v}" for k, v in per_step.items()))

    ran = sum(1 for k, v in results.items() if k.endswith(":crowd") and v == "ok")
    bad = [s for s, v in results.items() if v not in ("ok", "skipped")]
    if not args.no_mail:
        await mail_results(symbols, args.date, args.population, results, store)
    logger.info(
        "daily_run done - %s | crowd days ran=%d est. spend $%.3f",
        ", ".join(f"{s}={v}" for s, v in results.items()),
        ran,
        ran * ESTIMATED_USD_PER_CROWD_DAY,
    )
    if bad:
        logger.error("daily_run exiting 1 - problem steps: %s", ", ".join(bad))
        return 1
    return 0


if __name__ == "__main__":
    try:
        code = asyncio.run(main_async())
    finally:
        flush()
    raise SystemExit(code)
