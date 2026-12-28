"""
CLI entrypoint for the ledgered crowd, the daily newspaper, metrics and the track record.

The six-archetype chain and its report/PDF commands (`analysis`, `report`,
`simulation`, `weekly-report`, `customer-report`) were removed on 2026-09-18. Their 21 stored `simulation_runs` rows remain scoreable
through `evaluate`.

Commands
--------
crowd
    Run the ledgered crowd for one day or a replay range (~$0.03/day).

    python main.py crowd --symbol BTCUSDT
    python main.py crowd --replay-from 2026-08-15 --replay-to 2026-09-16 --skip-if-exists

crowd-day
    Print one stored crowd day in full: numbers and every person.
    Reads the DB only - zero cost.

    python main.py crowd-day --symbol BTCUSDT --date 2026-09-17 --journals

crowd-evaluate
    Score the stored crowd runs: cohort P&L, market-maker book, correlations,
    verdict hit rate with its denominator. Zero cost.

    python main.py crowd-evaluate --symbol BTCUSDT

anchor
    Tamper evidence for a stored crowd day: fingerprint it, chain it to the day before and
    timestamp the root on Bitcoin (OpenTimestamps). `upgrade` collects the Bitcoin  # pragma: allowlist secret
    attestation of pending rows; `verify` recomputes the fingerprints from the database
    and walks the chain (every row, or with --date the row that covers that day). Zero cost.

    python main.py anchor --symbol BTCUSDT --date 2026-11-14
    python main.py anchor upgrade
    python main.py anchor verify
    python main.py anchor starknet
    python main.py anchor starknet --dry-run

personas-sync
    Compare a population's home folders (app/people/personas/<population>/) with the
    personas table, which is what the runs read. Reads only by default: it prints every
    person and field that differ and a confirm code for exactly that difference. --apply
    writes the rows, and needs the code. Exit 3 = the table is stale and nothing was
    confirmed. deploy-kzai runs it before every release. Zero cost.

    python main.py personas-sync
    python main.py personas-sync --apply --confirm 1a2b3c4d

personas-show
    Print one person's folder (persona.yaml, card, voice) and their stored diary. Zero cost.

    python main.py personas-show --population crowd-v2 --code CAUT-04

assets-register
    Add a coin to the asset registry; the row goes into app/market/assets.py for review.

    python main.py assets-register --symbol ARBUSDT --decimals 4 --vol 6

inputs-db
    The private database that keeps what the model really received (docs/model-inputs.md): how much
    is in it and which roles could open it (exit 1 if any could). --create makes it, closes it to
    everyone but its owner and applies its tables; safe to run again. Zero cost.

    python main.py inputs-db
    python main.py inputs-db --create

inputs-show
    Check a day's kept inputs against the stored run: every decision there, every byte matching
    its hash (exit 1 if not). With --code, list one person's requests; with --seq too, print that
    request's body exactly as it was sent. Private text: do not paste it anywhere public. Zero cost.

    python main.py inputs-show --date 2026-12-28
    python main.py inputs-show --date 2026-12-28 --symbol BTCUSDT --code CAUT-04 --seq 1

newspaper
    Fetch or create the day's multi-source paper (~$0.09; reading is $0).

    python main.py newspaper --symbol BTCUSDT

metrics
    Stylized-facts statistics for a recent window versus full history. Zero cost.

    python main.py metrics --symbol BTCUSDT --window 90 --full-window 365
    python main.py metrics --symbol BTCUSDT --source db --json-out metrics.json

evaluate
    Legacy track record: scores the historical `simulation_runs` rows against
    what the market did. Reads persisted rows only - zero cost.

    python main.py evaluate --symbol BTCUSDT --horizon 1
    python main.py evaluate --symbol BTCUSDT --json-out track.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import date, datetime
from pathlib import Path
from typing import Sequence

from app.config.settings import settings
from app.crowd.config import DEFAULT_POPULATION_ID
from app.evaluation.track_record import DIRECTION_THRESHOLD_PCT
from app.infra.db.store import DataStore
from app.market.calendar import settled_day

DEFAULT_RECENT_WINDOW_DAYS = 90
DEFAULT_FULL_WINDOW_DAYS = 365


def _sep(char: str = "=", width: int = 68) -> None:
    print(char * width)


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="KZAI Finance: the ledgered crowd, the daily newspaper, stylized-facts metrics and the track record."
    )
    subparsers = parser.add_subparsers(dest="command")

    newspaper_parser = subparsers.add_parser(
        "newspaper",
        help="Fetch or create the day's multi-source newspaper. "
        "Creating spends ~$0.06-0.10 (6 searches + 2 mini calls); reading is $0.",
    )
    newspaper_parser.add_argument("--symbol", default=settings.default_symbol)
    newspaper_parser.add_argument("--date", type=_parse_date, default=settled_day())
    newspaper_parser.add_argument(
        "--no-create",
        action="store_true",
        help="Read-only: report the stored paper (or its absence) without searching. "
        "Past dates are always read-only — a paper researched today about a past "
        "date is hindsight (no-backfill rule).",
    )

    headlines_parser = subparsers.add_parser(
        "newspaper-headlines",
        help="Headlines and decks for a stored paper (global edition + the coin's desk). "
        "Dry run by default: prints, writes nothing. One Haiku call per edition (~$0.001-0.002).",
    )
    headlines_parser.add_argument("--symbol", default=settings.default_symbol)
    headlines_parser.add_argument("--date", type=_parse_date, default=settled_day())
    headlines_parser.add_argument("--write", action="store_true",
                                  help="store the rows (source=backfill) instead of printing only")

    metrics_parser = subparsers.add_parser(
        "metrics",
        help="Stylized-facts statistics for a symbol (zero LLM cost).",
    )
    metrics_parser.add_argument("--symbol", default=settings.default_symbol)
    metrics_parser.add_argument(
        "--window", type=int, default=DEFAULT_RECENT_WINDOW_DAYS,
        help="Recent window in days (default: %(default)s)",
    )
    metrics_parser.add_argument(
        "--full-window", type=int, default=DEFAULT_FULL_WINDOW_DAYS,
        help="Full-history window in days (default: %(default)s)",
    )
    metrics_parser.add_argument(
        "--source", choices=("provider", "db"), default="provider",
        help="Where to read closes from (default: %(default)s)",
    )
    metrics_parser.add_argument(
        "--provider-order", default=None,
        help="Comma-separated provider chain, e.g. yfinance,ccxt_kraken "
             "(default: settings.price_provider_order)",
    )
    metrics_parser.add_argument("--json-out", default=None, help="Write the report as JSON.")

    evaluate_parser = subparsers.add_parser(
        "evaluate",
        help="Track record of stored simulation runs vs realized moves (zero LLM cost).",
    )
    evaluate_parser.add_argument("--symbol", default=settings.default_symbol)
    evaluate_parser.add_argument(
        "--bias", choices=("short", "medium"), default="short",
        help="Which stored verdict to score: short = final_short_term_bias "
             "(next 1-2 daily closes), medium = final_medium_term_bias (~1 week). "
             "(default: %(default)s)",
    )
    evaluate_parser.add_argument(
        "--horizon", type=int, default=None,
        help="Days forward each verdict is judged over "
             "(default: 1 for --bias short, 7 for --bias medium)",
    )
    evaluate_parser.add_argument(
        "--window", type=int, default=None,
        help="Only score runs from the last N days (default: all stored runs)",
    )
    evaluate_parser.add_argument(
        "--threshold", type=float, default=None,
        help="UP/DOWN band edge in percent "
             f"(default: DIRECTION_THRESHOLD_PCT = {DIRECTION_THRESHOLD_PCT})",
    )
    evaluate_parser.add_argument(
        "--all-runs", action="store_true", default=False,  # pragma: allowlist secret
        help="Score every run, not just the latest of each day.",
    )
    evaluate_parser.add_argument("--json-out", default=None, help="Write the report as JSON.")

    crowd_parser = subparsers.add_parser(
        "crowd",
        help="Run the ledgered crowd for one day or a replay range. "
             "Papers are never created here: past days replay the paper stored on that day.",
    )
    crowd_parser.add_argument("--symbol", default=settings.default_symbol)
    crowd_parser.add_argument("--date", type=_parse_date, default=settled_day())
    crowd_parser.add_argument("--replay-from", type=_parse_date, default=None,
                              help="First day of a replay range (inclusive). Requires --replay-to.")
    crowd_parser.add_argument("--replay-to", type=_parse_date, default=None,
                              help="Last day of a replay range (inclusive).")
    crowd_parser.add_argument("--population", default=DEFAULT_POPULATION_ID,
                              help="Population id; minted on first use (default: %(default)s)")
    crowd_parser.add_argument("--seed", type=int, default=42)
    crowd_parser.add_argument("--skip-if-exists", action="store_true",
                              help="Skip days that already have a crowd run for this population.")
    crowd_parser.add_argument("--with-wakes", action="store_true",
                              help="Run the day's two wake-ups (08:00 and 16:00 UTC) before each close.")

    wake_parser = subparsers.add_parser(
        "wake",
        help="One wake-up of the crowd between two closes (08:00 or 16:00 UTC). Words only, no money moves.",
    )
    wake_parser.add_argument("--symbol", default=settings.default_symbol)
    wake_parser.add_argument("--date", type=_parse_date, default=None, help="UTC day (default: today)")
    wake_parser.add_argument("--slot", choices=("0800", "1600"), required=True)
    wake_parser.add_argument("--population", default=DEFAULT_POPULATION_ID)

    crowd_day_parser = subparsers.add_parser(
        "crowd-day",
        help="Print one stored crowd day in full: numbers and every person "
             "(zero LLM cost).",
    )
    crowd_day_parser.add_argument("--symbol", default=settings.default_symbol)
    crowd_day_parser.add_argument("--date", type=_parse_date, default=settled_day())
    crowd_day_parser.add_argument("--population", default=DEFAULT_POPULATION_ID)
    crowd_day_parser.add_argument("--journals", action="store_true",
                                  help="Also print every person's journal line.")

    crowd_eval_parser = subparsers.add_parser(
        "crowd-evaluate",
        help="Score stored crowd runs: cohort P&L, market-maker book, activity vs realized "
             "moves, verdict with denominator (zero LLM cost).",
    )
    crowd_eval_parser.add_argument("--symbol", default=settings.default_symbol)
    crowd_eval_parser.add_argument("--population", default=DEFAULT_POPULATION_ID)

    anchor_parser = subparsers.add_parser(
        "anchor",
        help="Tamper evidence: anchor a stored crowd day, upgrade pending proofs or verify the chain (zero cost).",
    )
    anchor_parser.add_argument(
        "action", nargs="?", choices=("run", "upgrade", "verify", "starknet"), default="run",
        help="run: anchor the stored days up to --date (default). upgrade: ask the "
             "calendars about pending proofs. verify: recompute and check the chain. "
             "starknet: publish pending digests to SealRegistry (no-op if STARKNET_* unset).",
    )
    anchor_parser.add_argument("--symbol", default=settings.default_symbol)
    anchor_parser.add_argument("--date", type=_parse_date, default=None,
                               help="run: the day to anchor (default: the day that just closed). "
                                    "verify: recompute only the row covering this day (default: every row).")
    anchor_parser.add_argument("--population", default=DEFAULT_POPULATION_ID)
    anchor_parser.add_argument(
        "--dry-run", action="store_true",
        help="starknet: plan the multicall without submitting a transaction.",
    )
    anchor_parser.add_argument(
        "--all-symbols", action="store_true",
        help="starknet: seal every coin in CROWD_SYMBOLS (default: --symbol only).",
    )

    sync_parser = subparsers.add_parser(
        "personas-sync",
        help="Compare a population's home folders with the personas table; "
        "--apply --confirm CODE writes the difference.",
    )
    sync_parser.add_argument("--population", default=DEFAULT_POPULATION_ID)
    sync_parser.add_argument("--apply", action="store_true", help="write the new and changed rows; needs --confirm")
    sync_parser.add_argument("--confirm", default=None, metavar="CODE",
                             help="the code the comparison printed; it covers that exact difference only")

    show_parser = subparsers.add_parser(
        "personas-show", help="Print one person's home folder and their stored diary. Zero cost.",
    )
    show_parser.add_argument("--population", default=DEFAULT_POPULATION_ID)
    show_parser.add_argument("--symbol", default=settings.default_symbol)
    show_parser.add_argument("--code", required=True, help="persona code, e.g. CAUT-04")
    show_parser.add_argument("--days", type=int, default=7, help="newest stored days to print")

    inputs_parser = subparsers.add_parser(
        "inputs-db", help="The private database of full model inputs: size and access; --create makes it.",
    )
    inputs_parser.add_argument("--create", action="store_true", help="make the database and its tables if missing")

    inputs_show_parser = subparsers.add_parser(
        "inputs-show", help="Check a day's kept model inputs, or print one request. Zero cost.",
    )
    inputs_show_parser.add_argument("--date", type=date.fromisoformat, required=True)
    inputs_show_parser.add_argument("--symbol", default=None, help="default: every coin")
    inputs_show_parser.add_argument("--code", default=None, help="persona code, e.g. CAUT-04")
    inputs_show_parser.add_argument("--seq", type=int, default=None, help="print this request's body; needs --code and --symbol")
    inputs_show_parser.add_argument("--population", default=DEFAULT_POPULATION_ID)

    assets_parser = subparsers.add_parser(
        "assets-register",
        help="Add a coin to the asset registry: writes one row into app/market/assets.py for review.",
    )
    assets_parser.add_argument("--symbol", required=True, help="Binance style, e.g. ARBUSDT")
    assets_parser.add_argument("--name", default=None, help="Full name; looked up on CoinGecko when omitted")
    assets_parser.add_argument("--coingecko-id", default=None, help="Looked up on CoinGecko when omitted")
    assets_parser.add_argument("--x-terms", default=None, help="X search clause (default: name OR ticker OR $TICKER)")
    assets_parser.add_argument("--keywords", default=None, help="Comma-separated news keywords (default: name, ticker)")
    assets_parser.add_argument("--decimals", type=int, default=4, help="Price decimals (default: %(default)s)")
    assets_parser.add_argument("--vol", type=float, default=5.0, help="Typical daily volatility %% (default: %(default)s)")
    assets_parser.add_argument("--yahoo-ticker", default=None, help="Only when Yahoo does not use <BASE>-USD")

    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.command is None:
        parser.print_help()
        raise SystemExit(2)
    return args


async def handle_headlines_command(args: argparse.Namespace, store: DataStore | None = None) -> None:
    """Write (or, by default, only print) the headlines of a stored paper."""
    from app.market.newspaper.headlines import headline_edition
    from app.market.newspaper.sections import GLOBAL_SYMBOL

    store = store or DataStore()
    await store.initialize()
    total = 0.0
    for edition in (GLOBAL_SYMBOL, args.symbol):
        status, batch = await headline_edition(store, edition, args.date, source="backfill", write=args.write)
        _sep()
        print(f"  {edition} {args.date}: {status}{'' if args.write else ' (dry run, nothing stored)'}")
        if batch is None:
            continue
        total += batch.cost_usd
        for row in batch.rows:
            print(f"\n  [{row.section}]")
            if row.headline:
                print(f"  {row.headline}")
                print(f"  {row.deck or ''}")
            else:
                print(f"  null - {row.warning}")
    _sep()
    print(f"  cost ${total:.4f}")


async def handle_newspaper_command(args: argparse.Namespace, store: DataStore | None = None) -> None:
    """Fetch or create the day's multi-source newspaper."""
    from app.market.newspaper.daily_newspaper_chain import get_or_create_daily_newspaper

    store = store or DataStore()
    await store.initialize()

    # Creation is forward-only: only the day that just closed (00:00 UTC) gets a new
    # paper; one "for" an older date would be researched on today's web — hindsight,
    # the exact leak the no-backfill rule prevents.
    create = not args.no_create and args.date == settled_day()
    if not args.no_create and args.date != settled_day():
        print(f"  NOTE: --date {args.date} is not the day that just closed ({settled_day()}) — read-only (no-backfill rule).")

    paper = await get_or_create_daily_newspaper(
        args.symbol, args.date, store, create_if_missing=create
    )

    _sep()
    print("  DAILY NEWSPAPER")
    _sep()
    print(f"  Symbol   : {args.symbol}")
    print(f"  Date     : {args.date}")
    if paper is None:
        print("  Status   : no paper stored" + ("" if create else " (read-only mode)"))
        _sep()
        return
    print(f"  Generated: {paper.generated_at}")
    print(f"  Sources  : {paper.sources_ok}/{paper.sources_total} ok")
    _sep("-")
    for theme, text in paper.digest.items():
        if text is None:
            print(f"  [{theme}] n/a")
        else:
            print(f"  [{theme}]")
            print(f"    {text}")
    if paper.warnings:
        _sep("-")
        print("  Warnings:")
        for w in paper.warnings:
            print(f"  - {w}")
    _sep()


async def _load_bars_from_provider(
    symbol: str, days: int, provider_order: list[str] | None
) -> tuple[list, str]:
    from datetime import timedelta

    from app.infra.prices.factory import create_price_provider

    provider = create_price_provider(provider_order)
    # A few extra calendar days so weekends/gaps still leave `days` bars.
    start = datetime.utcnow() - timedelta(days=int(days * 1.15) + 5)
    bars = await provider.get_ohlcv(symbol, "1d", start)
    return bars, (bars[-1].provider if bars else provider.provider_name)


async def _load_closes_from_provider(
    symbol: str, days: int, provider_order: list[str] | None
) -> tuple[list[float], str]:
    bars, source_name = await _load_bars_from_provider(symbol, days, provider_order)
    return [b.close for b in bars], source_name


async def _load_closes_from_db(symbol: str, days: int) -> tuple[list[float], str]:
    from datetime import timedelta

    store = DataStore()
    await store.initialize()
    end = date.today()
    prices = await store.fetch_prices(symbol, end - timedelta(days=days), end)
    return [p.close for p in sorted(prices, key=lambda p: p.date)], "database"


def _fmt_metric(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


async def handle_metrics_command(args: argparse.Namespace) -> None:
    """Stylized-facts statistics for one symbol. Zero LLM calls, zero cost."""
    from app.market.analytics import (
        compute_stylized_facts,
        latest_rsi,
        stylized_facts_distance,
    )

    provider_order = (
        [p.strip() for p in args.provider_order.split(",") if p.strip()]
        if args.provider_order
        else None
    )

    if args.source == "db":
        closes, source_name = await _load_closes_from_db(args.symbol, args.full_window)
    else:
        closes, source_name = await _load_closes_from_provider(
            args.symbol, args.full_window, provider_order
        )

    if len(closes) < 2:
        print(f"No usable price history for {args.symbol} from {source_name}.")
        return

    full = compute_stylized_facts(prices=closes, label=f"full_{args.full_window}d")
    recent = compute_stylized_facts(
        prices=closes[-(args.window + 1):], label=f"recent_{args.window}d"
    )
    drift = stylized_facts_distance(recent, full)

    _sep()
    print("  STYLIZED FACTS")
    _sep()
    print(f"  Symbol           : {args.symbol}")
    print(f"  Source           : {source_name}")
    print(f"  Closes loaded    : {len(closes)}")
    print(f"  Latest RSI(14)   : {_fmt_metric(latest_rsi(closes), 2)}")
    _sep("-")
    print(f"  {'Metric':<28}{recent.label:>14}{full.label:>14}")
    _sep("-")
    rows = [
        ("observations", float(recent.n_observations), float(full.n_observations), 0),
        ("std_return (daily sigma)", recent.std_return, full.std_return, 5),
        ("excess_kurtosis", recent.excess_kurtosis, full.excess_kurtosis, 3),
        ("acf_return_1", recent.acf_return_1, full.acf_return_1, 3),
        ("acf_abs_1", recent.acf_abs_1, full.acf_abs_1, 3),
        ("acf_abs_5", recent.acf_abs_5, full.acf_abs_5, 3),
        ("acf_abs_10", recent.acf_abs_10, full.acf_abs_10, 3),
        ("acf_abs_20", recent.acf_abs_20, full.acf_abs_20, 3),
        ("volatility_clustering", recent.volatility_clustering_score,
         full.volatility_clustering_score, 3),
        ("hill_right (pump tail)", recent.hill_right, full.hill_right, 3),
        ("hill_left (crash tail)", recent.hill_left, full.hill_left, 3),
    ]
    for label, recent_value, full_value, digits in rows:
        print(f"  {label:<28}{_fmt_metric(recent_value, digits):>14}"
              f"{_fmt_metric(full_value, digits):>14}")
    _sep("-")
    print(f"  Regime drift (recent vs full): {drift.distance:.4f}"
          f"   [0 = identical fingerprint]")
    if drift.contributions:
        print("  Largest contributors:")
        for c in drift.contributions[:3]:
            print(f"    {c.metric:<24} w={c.weight:<5.3f} "
                  f"recent={c.model_value:<10.4f} full={c.real_value:<10.4f} "
                  f"contrib={c.contribution:.4f}")
    if drift.skipped_metrics:
        print(f"  Skipped (insufficient data): {', '.join(drift.skipped_metrics)}")
    _sep()
    print("  Zero LLM calls. For informational purposes only. Not financial advice.")
    _sep()

    if args.json_out:
        payload = {
            "symbol": args.symbol,
            "source": source_name,
            "closes_loaded": len(closes),
            "latest_rsi": latest_rsi(closes),
            "recent": recent.model_dump(),
            "full": full.model_dump(),
            "drift": drift.model_dump(),
        }
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, default=str)  # pragma: allowlist secret
        print(f"  JSON written to {args.json_out}")


def _fmt_rate(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


async def handle_evaluate_command(args: argparse.Namespace) -> None:
    """Track record of stored simulation runs. Reads the DB only — zero cost."""
    from datetime import timedelta

    from app.evaluation.models import MIN_CREDIBLE_SAMPLE
    from app.evaluation.track_record import evaluate_track_record

    store = DataStore()
    await store.initialize()
    simulations = await store.fetch_all_simulations(args.symbol)
    prices = await store.fetch_all_prices(args.symbol)

    if args.window:
        cutoff = date.today() - timedelta(days=args.window)
        simulations = [r for r in simulations if r.simulation_date >= cutoff]

    if not simulations:
        print(f"No stored simulation runs for {args.symbol}. Run `main.py simulation` first.")
        return

    # The horizon must match the question the bias answered: short-term bias is
    # defined as the next 1-2 daily closes, medium-term as ~1 week.
    horizon = args.horizon if args.horizon else (7 if args.bias == "medium" else 1)

    report = evaluate_track_record(
        simulations=simulations,
        prices=prices,
        horizon_days=horizon,
        threshold_pct=args.threshold,
        latest_run_only=not args.all_runs,
        bias_field=args.bias,
    )

    _sep()
    print("  TRACK RECORD")
    _sep()
    print(f"  Symbol           : {report.symbol}")
    print(f"  Bias scored      : {report.bias_field}-term")
    print(f"  Horizon          : {report.horizon_days}d   "
          f"Threshold: +/-{report.threshold_pct:.2f}%")
    print(f"  Run policy       : {'all runs' if args.all_runs else 'latest run per day'}")
    _sep("-")
    print(f"  Runs available   : {report.n_runs_available}")
    print(f"  Superseded       : {report.n_runs_superseded}")
    print(f"  Not yet scoreable: {report.n_skipped_no_realized_price}  (no realized close)")
    print(f"  Evaluated days   : {report.n_evaluated}")
    _sep("-")
    print(f"  Hit rate             : {_fmt_rate(report.hit_rate)}"
          f"   ({report.n_evaluated} days)")
    print(f"  Directional hit rate : {_fmt_rate(report.directional_hit_rate)}"
          f"   ({report.n_directional} days, realized-NEUTRAL excluded)")
    # A hit rate is unreadable without the spread of the thing being scored: a
    # verdict stuck on one value scores the base rate and looks like skill.
    variance = report.bias_variance
    if variance and variance.n:
        print(f"  Verdict spread       : {variance.distinct_values} distinct value(s)"
              f"   (dominant '{variance.dominant_value}' "
              f"{_fmt_rate(variance.dominant_share)} of {variance.n} runs)")
    _sep("-")
    print(f"  {'Predicted bias':<18}{'n':>5}{'hits':>7}{'hit rate':>12}")
    for row in report.bias_breakdown:
        print(f"  {row.bias:<18}{row.n:>5}{row.hits:>7}{_fmt_rate(row.hit_rate):>12}")
    _sep("-")
    print(f"  {'Confidence bucket':<18}{'n':>5}{'hits':>7}{'observed':>12}{'mean conf':>12}")
    for index, bucket in enumerate(report.calibration):
        # The top bucket is closed on the right so confidence 1.0 has a home.
        closing = "]" if index == len(report.calibration) - 1 else ")"
        label = f"[{bucket.lower:.1f}-{bucket.upper:.1f}{closing}"
        print(f"  {label:<18}{bucket.n:>5}{bucket.hits:>7}"
              f"{_fmt_rate(bucket.observed_accuracy):>12}"
              f"{_fmt_rate(bucket.mean_confidence):>12}")

    if report.days:
        _sep("-")
        print(f"  {'Date':<12}{'predicted':>11}{'realized':>10}{'move':>9}"
              f"{'conf':>7}{'hit':>5}")
        for day in report.days:
            print(f"  {str(day.simulation_date):<12}{day.predicted:>11}{day.realized:>10}"
                  f"{day.pct_change:>+8.2f}%{day.confidence:>7.0%}"
                  f"{('OK' if day.hit else 'X'):>5}")

    _sep()
    if report.is_degenerate:
        variance = report.bias_variance
        print(f"  DEGENERATE: final_{report.bias_field}_term_bias was "
              f"'{variance.dominant_value}' in {_fmt_rate(variance.dominant_share)} of")
        print(f"  {variance.n} runs. A verdict that does not vary scores the base rate of "
              f"whatever it")
        print("  names, so the hit rate above measures the market, not the model.")
    degenerate_cohorts = report.degenerate_archetypes
    if degenerate_cohorts:
        print(f"  DEGENERATE COHORTS: {', '.join(sorted(degenerate_cohorts))}")
        print("  These archetypes emitted effectively one action across every run — they "
              "have")
        print("  stopped responding to their inputs and are dead weight in the aggregate.")
    if not report.is_statistically_credible:
        print(f"  CAVEAT: {report.n_evaluated} evaluated day(s) is below the "
              f"{MIN_CREDIBLE_SAMPLE}-day minimum for a")
        print("  meaningful hit rate. These numbers are a plumbing check, not a track record.")
    print("  Zero LLM calls. For informational purposes only. Not financial advice.")
    _sep()

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(report.model_dump(), handle, ensure_ascii=False, indent=2, default=str)  # pragma: allowlist secret
        print(f"  JSON written to {args.json_out}")


async def _hourly(symbol: str, day) -> list:
    """The day's hourly (UTC time, close) from the exchange, for a wake-up."""
    from datetime import datetime, time, timedelta, timezone

    from app.infra.prices.factory import create_price_provider

    start = datetime.combine(day, time(0, 0))
    try:
        bars = await create_price_provider(["ccxt"]).get_ohlcv(symbol, "1h", start, start + timedelta(days=1))
    except Exception as exc:  # noqa: BLE001 - a wake without hourly prices still sees yesterday's close
        print(f"  hourly prices unavailable: {exc!r}")
        return []
    # A bar is known at its close: label it with its end, so 08:00 sees the 07:00-08:00 bar, not 08:00-09:00.
    return [(b.timestamp.astimezone(timezone.utc) + timedelta(hours=1), float(b.close)) for b in bars]


async def _wake(store, symbol: str, day, slot: str, population: str) -> list:
    from datetime import time

    from app.crowd.wakes import run_wake

    at = time(int(slot[:2]), int(slot[2:]))
    wakes = await run_wake(symbol, day, at, store, population, await _hourly(symbol, day))
    looked = [w for w in wakes if w.looked]
    print(f"  {day}  wake-{slot}  looked={len(looked)}/{len(wakes)}  posts={sum(1 for w in wakes if w.post)}  "
          f"follow_changes={sum(1 for w in wakes if w.follow or w.unfollow)}  cost=${sum(w.cost_usd for w in wakes):.4f}")
    return wakes


async def handle_wake_command(args: argparse.Namespace, store: DataStore | None = None) -> int:
    """One wake-up of the crowd. Words only."""
    from datetime import datetime, timezone

    store = store or DataStore()
    await store.initialize()
    day = args.date or datetime.now(timezone.utc).date()
    await _wake(store, args.symbol, day, args.slot, args.population)
    return 0


async def handle_crowd_command(args: argparse.Namespace, store: DataStore | None = None) -> int:
    """Run the ledgered crowd for one day or a replay range."""
    from datetime import timedelta

    from app.crowd.chain import run_crowd_day

    store = store or DataStore()
    await store.initialize()

    if (args.replay_from is None) != (args.replay_to is None):
        print("--replay-from and --replay-to must be given together")
        return 1
    if args.replay_from is not None:
        if args.replay_to >= settled_day():
            print(f"replay range must end before {settled_day()} (the day that just closed is a live run: use --date)")
            return 1
        days = [args.replay_from + timedelta(days=i) for i in range((args.replay_to - args.replay_from).days + 1)]
    else:
        if args.date > settled_day():
            print(f"{args.date} has not closed yet (daily bars close 00:00 UTC; latest closed day is {settled_day()})")
            return 1
        days = [args.date]

    total_cost = 0.0
    failures = 0
    _sep()
    print(f"  CROWD  {args.symbol}  population={args.population}  days={len(days)}")
    _sep()
    for day in days:
        if args.skip_if_exists:
            existing = await store.fetch_crowd_runs(args.population, args.symbol, day, day)
            if existing:
                print(f"  {day}  skip - {len(existing)} run(s) stored")
                continue
        if getattr(args, "with_wakes", False):  # pragma: allowlist secret
            for slot in ("0800", "1600"):
                wakes = await _wake(store, args.symbol, day, slot, args.population)
                total_cost += sum(w.cost_usd for w in wakes)
        record = await run_crowd_day(args.symbol, day, store, population_id=args.population, seed=args.seed)
        if record is None:
            print(f"  {day}  no close stored - skipped")
            continue
        total_cost += record.cost_usd
        stored = not any(w.startswith("NOT STORED") for w in record.warnings)
        if not stored:
            failures += 1
        print(
            f"  {day}  {record.mode:6} verdict={record.verdict:8} net=${record.net_flow_usd:>12,.0f} "
            f"gross=${record.gross_flow_usd:>12,.0f} B/S/H={record.heads_buy}/{record.heads_sell}/{record.heads_hold} "
            f"fb={record.n_fallback} mm_eq=${record.market_maker.equity_usd:>10,.0f} "
            f"cost=${record.cost_usd:.4f}{'' if stored else '  NOT STORED'}"
        )
        for w in record.warnings:
            if not w.startswith("Newspaper sections unavailable"):
                print(f"      - {w}")
    _sep("-")
    print(f"  total est. cost ${total_cost:.4f}   persist failures={failures}")
    _sep()
    return 1 if failures else 0


def _wrap(text: str, width: int = 88, indent: str = "    ") -> str:
    import textwrap

    return "\n".join(
        textwrap.fill(par, width=width, initial_indent=indent, subsequent_indent=indent)
        for par in (text or "").split("\n") if par.strip()
    )


async def handle_crowd_day_command(args: argparse.Namespace) -> int:
    """One stored crowd day, printed in full. Reads the DB only - zero cost."""
    from app.evaluation.crowd_record import run_flow_split

    store = DataStore()
    await store.initialize()
    runs = await store.fetch_crowd_runs(args.population, args.symbol, args.date, args.date)
    if not runs:
        print(f"No crowd run stored for {args.symbol} / {args.population} on {args.date}.")
        return 0
    run = runs[-1]  # newest run of the day
    days = await store.fetch_persona_days(run.run_id)
    views = [v for v in await store.fetch_persona_stop_views(args.population, args.symbol, args.date, args.date)
             if v.run_id == run.run_id]
    market = run.payload.get("market", {})
    sentiment = run.payload.get("sentiment", {})

    _sep()
    print(f"  CROWD DAY  {run.symbol}  {run.simulation_date}  ({run.mode})   population={run.population_id}"
          f"{'   [' + str(len(runs)) + ' runs stored, newest shown]' if len(runs) > 1 else ''}")
    _sep()
    print(f"  Close {market.get('close')}   24h {market.get('price_change_24h_pct')}%   7d {market.get('price_change_7d_pct')}%   "
          f"RSI {market.get('rsi')}   vol {market.get('volatility')}% ({market.get('vol_regime')})")
    print(f"  Sentiment overall {sentiment.get('overall')}  trader {sentiment.get('trader')}  asset {sentiment.get('asset')}  "
          f"fed {sentiment.get('fed')}  politics {sentiment.get('politics')}")
    print(f"  Paper sections: {', '.join(run.payload.get('newspaper_sections_present') or []) or 'none'}")
    _sep("-")
    print(f"  Verdict {run.verdict.upper()}   net ${run.net_flow_usd:,.0f}   gross ${run.gross_flow_usd:,.0f}   "
          f"flow {run.flow_ratio * 100:+.2f}% of equity (margin {run.verdict_margin * 100:.0f}%)   activity {run.activity_ratio * 100:.2f}%")
    print(f"  Heads buy/sell/hold {run.heads_buy}/{run.heads_sell}/{run.heads_hold}   herding heads {run.headcount_herding}  capital {run.capital_herding}   "
          f"crowd equity ${run.crowd_equity_usd:,.0f}")
    mm = run.market_maker
    print(f"  Market-maker book: inventory {mm.inventory_units:+.4f} units   cash ${mm.cash_usd:,.0f}   equity ${mm.equity_usd:,.0f}   fees ${mm.fee_income_usd:,.0f}")
    print(f"  Calls {run.n_called}/{run.n_personas}  fallbacks {run.n_fallback}   cost ${run.cost_usd:.4f}")
    for w in run.warnings:
        print(f"  ! {w}")
    _sep("-")
    print(f"  {'person':10}{'model':26}{'act':5}{'trigger':24}{'order $':>12}{'equity $':>13}{'pnl %':>8}  mood")
    for d in sorted(days, key=lambda x: (x.archetype, x.persona_code)):
        pnl = d.state_after.unrealized_pnl_pct
        print(f"  {d.persona_code:10}{d.model[:25]:26}{d.order.side.value:5}{d.decision.trigger[:23]:24}"
              f"{d.order.usd:>12,.0f}{d.state_after.equity_usd:>13,.0f}{(f'{pnl:+.1f}' if pnl is not None else 'n/a'):>8}  {d.state_after.mood}"
              f"{'  [fallback]' if d.decision.is_fallback else ''}")
        if args.journals and d.decision.journal:
            print(_wrap(d.decision.journal, indent="      > "))
    split = run_flow_split(run, days)
    if split is not None:
        _sep("-")
        print(f"  Own decisions {split.own.flow_ratio * 100:+.2f}% of equity ({split.own_verdict})   "
              f"automatic orders {split.automatic.flow_ratio * 100:+.2f}%"
              + "".join(f"   {r.rule} ${r.net_usd:,.0f}" for r in split.rules))
    if views:
        _sep("-")
        print("  Asked although their stop sold for them (opinions, not orders; docs/stop-views.md)")
        for v in views:
            d = v.decision
            print(f"  {v.persona_code:10}would {d.action.value:5}{d.size_pct:>5.0f}%   tomorrow {d.outlook_tomorrow or 'n/a':15}"
                  f"{'' if v.would_have_looked else 'would have slept   '}${v.cost_usd:.4f}"
                  f"{'  [fallback]' if d.is_fallback else ''}")
            if args.journals and d.plan:
                print(_wrap(d.plan, indent="      > "))
    _sep()
    return 0


async def handle_crowd_evaluate_command(args: argparse.Namespace) -> int:
    """Score the stored crowd runs. Reads the DB only - zero cost."""
    from app.evaluation.crowd_record import evaluate_crowd

    store = DataStore()
    await store.initialize()
    runs = await store.fetch_all_crowd_runs(args.population, args.symbol)
    if not runs:
        print(f"No stored crowd runs for {args.symbol} / {args.population}. Run `main.py crowd` first.")
        return 0
    days = await store.fetch_population_days(args.population, args.symbol)
    prices = await store.fetch_all_prices(args.symbol)
    report = evaluate_crowd(runs, days, prices)

    def pct(v):
        return "n/a" if v is None else f"{v:+.2f}%"

    _sep()
    print(f"  CROWD TRACK RECORD  {report.symbol}  population={report.population_id}")
    _sep()
    print(f"  Runs stored       : {report.n_runs}   days scored (latest per day): {report.n_days_scored}   modes: {report.mode_counts}")
    print(f"  Window            : {report.first_day} -> {report.last_day}")
    print(f"  Crowd equity      : ${report.crowd_start_equity_usd:,.0f} -> ${report.crowd_end_equity_usd:,.0f}  "
          f"({pct(report.crowd_pnl_pct)})   buy-and-hold over the window: {pct(report.buy_and_hold_pct)}")
    print(f"  Market maker book : P&L ${report.mm_pnl_usd:,.0f}  (fees ${report.mm_fee_income_usd:,.0f})")
    print(f"  Est. LLM cost     : ${report.total_cost_usd:.4f}")
    _sep("-")
    print("  Cohort P&L (marked to real closes)")
    print(f"  {'archetype':22}{'n':>3}{'start $':>13}{'end $':>13}{'pnl %':>9}{'buy':>6}{'sell':>6}{'hold':>6}{'fb':>4}")
    for c in report.cohorts:
        pnl = "n/a" if c.pnl_pct is None else f"{c.pnl_pct:.2f}"
        print(f"  {c.archetype:22}{c.n_personas:>3}{c.start_equity_usd:>13,.0f}{c.end_equity_usd:>13,.0f}"
              f"{pnl:>9}{c.n_buys:>6}{c.n_sells:>6}{c.n_holds:>6}{c.n_fallback:>4}")
    _sep("-")
    print(f"  Correlations (n={report.n_corr} days with a next close)")
    print(f"    activity vs |next-day return| : {report.corr_activity_absret}")
    print(f"    net flow vs next-day return   : {report.corr_flow_nextret}")
    print(f"    implied move vs real move     : {report.corr_implied_real}")
    _sep("-")
    print(f"  Verdict (secondary, +/-1% band, 1 day): hit {_fmt_rate(report.verdict_hit_rate)} of n={report.verdict_n}   "
          f"always-neutral baseline {_fmt_rate(report.neutral_baseline)}   spread {report.verdict_spread}")
    _sep("-")
    print("  Per model")
    for m in report.models:
        print(f"    {m.model:28} n={m.n_decisions:4} fallback={m.n_fallback:3} shares={m.action_shares} "
              f"latency={m.mean_latency_s}s cost=${m.cost_usd:.4f}")
    _sep()
    return 0


async def handle_anchor_command(args: argparse.Namespace, store: DataStore | None = None) -> int:
    """Anchor a stored day, upgrade pending proofs or verify the chain. Exit 1 when a check fails."""
    from app.anchors.service import anchor_day, upgrade_pending, verify_chain
    from app.anchors.starknet_seal import publish_pending_seals

    store = store or DataStore()
    await store.initialize()
    symbol = args.symbol.strip().upper()
    _sep()
    if args.action == "starknet":
        symbols = list(settings.crowd_symbols) if getattr(args, "all_symbols", False) else [symbol]  # pragma: allowlist secret
        print(f"  ANCHOR STARKNET  {', '.join(symbols)} / {args.population}"
              + ("   dry-run" if args.dry_run else ""))
        _sep("-")
        lines = await publish_pending_seals(
            store, symbols=symbols, population_id=args.population, dry_run=args.dry_run,
        )
        for line in lines:
            print(f"  {line}")
        _sep()
        return 0
    if args.action == "verify":
        checks = await verify_chain(store, symbol, args.population, args.date)
        mark = {True: "ok", False: "FAIL", None: "-"}  # pragma: allowlist secret
        print(f"  ANCHOR VERIFY  {symbol} / {args.population}   {len(checks)} row(s)"
              + (f"   hashes recomputed for {args.date} only" if args.date else ""))
        _sep("-")
        for c in checks:
            print(f"  {c.day}  {'genesis' if c.is_genesis else 'day':9}chain {mark[c.chain_ok]:6}"
                  f"public_hash {mark[c.public_ok]:6}full_hash {mark[c.full_ok]}"
                  + (f"   {c.unverifiable}" if c.unverifiable else ""))
        bad = [str(c.day) for c in checks if not c.ok]
        recomputed = sum(1 for c in checks if c.public_ok is not None or c.unverifiable)
        _sep("-")
        if not checks:
            print("  no anchors stored for this crowd")
        elif not recomputed:
            print(f"  no anchor covers {args.date}")
        elif bad:
            changed = any(False in (c.chain_ok, c.public_ok, c.full_ok) for c in checks)  # pragma: allowlist secret
            print(f"  {'FAILED' if changed else 'NOT VERIFIED'}: {', '.join(bad)}")
        else:
            print(f"  OK: {len(checks)} row(s) chained, {recomputed} recomputed from the database")
        _sep()
        return 0 if recomputed and not bad else 1
    if args.action == "upgrade":
        changed = await upgrade_pending(store, symbol, args.population)
        print(f"  ANCHOR UPGRADE  {symbol} / {args.population}   {len(changed)} row(s) changed")
    else:
        day = args.date or settled_day()
        changed = await anchor_day(store, symbol, args.population, day)
        print(f"  ANCHOR  {symbol} / {args.population}   up to {day}   {len(changed)} row(s) written")
    _sep("-")
    for a in changed:
        proof = f"{len(a.ots_proof)} bytes" if a.ots_proof else "none"
        height = f", block {a.bitcoin_height}" if a.bitcoin_height is not None else ""
        print(f"  {a.day}  {'genesis' if a.is_genesis else 'day':9}root {a.root}  proof {proof} ({a.ots_status}{height})")  # pragma: allowlist secret
    _sep()
    return 0


async def handle_personas_sync_command(args: argparse.Namespace, store: DataStore | None = None) -> int:
    """Folders against the personas table, field by field; writes only with --apply and the
    code of the difference it finds. 0 = the runs read what the folders say, or the code
    matches; 3 = they do not and nothing confirmed it."""
    from app.crowd.population import sync_population

    store = store or DataStore()
    # The comparison must work under the API's role, which can only SELECT.
    await store.initialize(create_tables=args.apply)
    report = await sync_population(store, args.population, apply=args.apply, confirm=args.confirm or "")
    _sep()
    print(f"  PERSONAS SYNC  {report.summary()}")
    _sep("-")
    for label, codes in (("new", report.new), ("changed", report.changed), ("only in table", report.only_in_table)):
        if codes:
            print(f"  {label:14}: {', '.join(codes)}")
    for code, changes in report.changes.items():
        for change in changes:
            print(f"  {code} {change.field}")
            print(f"    table: {change.stored!r}")
            print(f"    file:  {change.file!r}")
    confirmed = report.confirm_code is None or args.confirm == report.confirm_code
    if args.confirm and not confirmed:
        print(f"  code {args.confirm} is not for this difference - nothing written")
    if report.confirm_code and not report.applied:
        print(f"  confirm code: {report.confirm_code}")
        print("  not written; --apply --confirm with this code writes it, for future runs only")
    _sep()
    return 3 if not confirmed and (args.apply or report.stale) else 0


async def handle_personas_show_command(args: argparse.Namespace) -> int:
    """One person: the folder in full, then their newest stored days. Reads only."""
    from app.crowd.population import load_home, spec_to_yaml

    try:
        home = load_home(args.population, args.code)
    except (FileNotFoundError, ValueError) as exc:
        print(f"no valid home for {args.population}/{args.code}: {exc}")
        return 1
    _sep()
    print(f"  {home.home_path}   {home.spec.archetype} / {home.spec.subtype}   model {home.spec.model}")
    _sep("-")
    print(spec_to_yaml(home.spec))
    print("  CARD")
    print(_wrap(home.card.strip()))
    print("  VOICE")
    print(_wrap(home.voice.strip() or "(none)"))
    store = DataStore()
    await store.initialize()
    days = [d for d in await store.fetch_population_days(args.population, args.symbol) if d.persona_code == args.code]
    _sep("-")
    if not days:
        print("  no stored days for this person")
    for d in sorted(days, key=lambda x: x.simulation_date)[-args.days:]:
        pnl = d.state_after.unrealized_pnl_pct
        print(f"  {d.simulation_date}  {d.order.side.value:5}{d.decision.trigger[:20]:21}order ${d.order.usd:>11,.0f}"
              f"  equity ${d.state_after.equity_usd:>11,.0f}  pnl {(f'{pnl:+.1f}%' if pnl is not None else 'n/a'):>7}  {d.state_after.mood}")
        if d.decision.journal:
            print(_wrap(d.decision.journal, indent="      > "))
    _sep()
    return 0


async def handle_inputs_db_command(args: argparse.Namespace) -> int:
    from app.infra.model_inputs import store as inputs

    if not settings.inputs_database_url:
        print("KZAI_INPUTS_DATABASE_URL is not set: model inputs are not kept here.")
        return 1
    if args.create:
        await inputs.create_database(settings.inputs_database_url)
    status = await inputs.database_status(settings.inputs_database_url)
    print(f"Inputs database: {status['decisions']} decisions, {status['requests']} requests, "
          f"{status['first_day']} to {status['last_day']}, {status['bytes'] / 1e6:.1f} MB")
    others = status["others_who_can_open_it"]
    print("Other roles that can open it:", ", ".join(others) or "none")
    return 1 if others else 0


async def handle_inputs_show_command(args: argparse.Namespace) -> int:
    from app.infra.model_inputs import store as inputs

    address = settings.inputs_database_url
    if not address:
        print("KZAI_INPUTS_DATABASE_URL is not set: model inputs are not kept here.")
        return 1
    if args.seq is not None and not (args.code and args.symbol):
        print("--seq needs --code and --symbol")
        return 2
    found = await inputs.find(address, args.date, args.symbol, args.code)
    if args.code:
        for call in found:
            for r in await inputs.load(address, call["call_id"]):
                if args.seq is None:
                    print(f"{call['symbol']} {call['persona_code']} run={call['run_id']} seq={r['seq']} {r['kind']} "
                          f"model={r['model_answered'] or r['model_asked']} status={r['status']} "
                          f"bytes={r['body_bytes']} {r['content']} settings={r['settings']}")
                elif r["seq"] == args.seq:
                    print(r["body"].decode("utf-8") if r["body"] is not None else f"({r['content']}: {r['content_note']})")
        return 0 if found else 1

    kept = {(c["run_id"], c["persona_code"], c["input_hash"]): c["call_id"] for c in found if c["run_id"]}
    store = DataStore()
    problems = 0
    for symbol in [args.symbol] if args.symbol else settings.crowd_symbols:
        for run in await store.fetch_crowd_runs(args.population, symbol, args.date, args.date):
            asked = [d for d in await store.fetch_persona_days(run.run_id) if d.input_hash]
            missing, damaged = [], []
            for d in asked:
                call_id = kept.get((run.run_id, d.persona_code, d.input_hash))
                if call_id is None:
                    missing.append(d.persona_code)
                    continue
                try:
                    rows = await inputs.load(address, call_id)
                    if rows[0]["body"] is None or rows[0]["first_user_sha256"] != d.input_hash:
                        damaged.append(d.persona_code)
                except inputs.DamagedRecord:
                    damaged.append(d.persona_code)
            problems += len(missing) + len(damaged)
            print(f"{symbol} {args.date} run={run.run_id}: {len(asked)} decisions, "
                  f"{len(asked) - len(missing) - len(damaged)} kept and matching"
                  + (f", missing: {', '.join(missing)}" if missing else "")
                  + (f", withheld or damaged: {', '.join(damaged)}" if damaged else ""))
    return 1 if problems else 0


async def handle_assets_register_command(args: argparse.Namespace) -> int:
    from pathlib import Path

    import app.market.assets as registry
    from app.infra.services.coingecko_service import search_coin

    symbol = args.symbol.strip().upper()
    base = symbol.removesuffix("USDT").removesuffix("USDC").removesuffix("USD")
    name, coin_id = args.name, args.coingecko_id
    if name is None or coin_id is None:
        match = await search_coin(base)
        if match is None:
            print(f"CoinGecko knows no coin with the ticker {base}. Pass --name and --coingecko-id.")
            return 1
        name, coin_id = name or match.name, coin_id or match.coingecko_id
    x_terms = args.x_terms or f"{name.lower()} OR ${base}"
    keywords = [k.strip() for k in args.keywords.split(",")] if args.keywords else [name, base]
    asset = registry.make_asset(symbol, name, coin_id, x_terms, keywords, args.decimals, args.vol, args.yahoo_ticker)
    path = Path(registry.__file__)
    path.write_text(registry.insert_row(path.read_text(encoding="utf-8"), asset), encoding="utf-8")
    print(f"Registered {symbol} ({name}, CoinGecko id {coin_id}) in {path.name}. Review the row and commit it.")
    return 0


async def main_async(argv: Sequence[str] | None = None):
    import sys as _sys

    # Windows consoles default to cp1252; stored journals and notes carry real
    # punctuation (narrow spaces, dashes). Never let a print kill a $0 command.
    for stream in (_sys.stdout, _sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - not a real console
            pass
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)   # the repo's one .env, at its root  # pragma: allowlist secret

    from app.config.settings import settings as _settings
    print("Langfuse:", _settings.langfuse_base_url,
          "keys set:", bool(_settings.langfuse_public_key and _settings.langfuse_secret_key),
          "enabled:", _settings.langfuse_tracing_enabled)

    args = parse_args(argv)
    if args.command == "newspaper":
        return await handle_newspaper_command(args)
    if args.command == "newspaper-headlines":
        return await handle_headlines_command(args)
    if args.command == "metrics":
        return await handle_metrics_command(args)
    if args.command == "evaluate":
        return await handle_evaluate_command(args)
    if args.command == "crowd":
        return await handle_crowd_command(args)
    if args.command == "wake":
        return await handle_wake_command(args)
    if args.command == "crowd-evaluate":
        return await handle_crowd_evaluate_command(args)
    if args.command == "crowd-day":
        return await handle_crowd_day_command(args)
    if args.command == "anchor":
        # The result is the exit code: a failed verification must stop a script.
        code = await handle_anchor_command(args)
        if code:
            raise SystemExit(code)
        return code
    if args.command == "personas-sync":
        # The result is the exit code: stale rows must stop a deploy.
        code = await handle_personas_sync_command(args)
        if code:
            raise SystemExit(code)
        return code
    if args.command == "personas-show":
        return await handle_personas_show_command(args)
    if args.command in ("inputs-db", "inputs-show"):
        code = await (handle_inputs_db_command if args.command == "inputs-db" else handle_inputs_show_command)(args)
        if code:
            raise SystemExit(code)
        return code
    if args.command == "assets-register":
        return await handle_assets_register_command(args)
    raise SystemExit(f"unknown command: {args.command}")


if __name__ == "__main__":
    from app.infra.services.tracing import flush

    try:
        asyncio.run(main_async())
    finally:
        flush()
