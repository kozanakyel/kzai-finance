"""
CLI entrypoint for analysis, report generation, and market simulation.

Commands
--------
analysis
    Price data → news → sentiment printed to terminal.

    python main.py analysis --symbol ETHUSDT --days 7
    python main.py analysis --symbol BTCUSDT --days 30 --date 2026-05-10

report
    Full Bloomberg-style Markdown + PDF report (Phase 1 pipeline).

    python main.py report --symbol ETHUSDT --lookback-days 7 --formats md,pdf
    python main.py report --symbol BTCUSDT --lookback-days 30 --formats md
    python main.py report --symbol ETHUSDT --lookback-days 7 --formats md,pdf --date 2026-05-10

report --simulate
    Same as report but also runs the Phase 2 simulation (personality agents,
    game theory, market maker) and appends the result to the terminal output.

    python main.py report --symbol ETHUSDT --lookback-days 7 --formats md,pdf --simulate

simulation
    Phase 2 simulation only — no report files written, result printed to terminal.

    python main.py simulation --symbol ETHUSDT --lookback-days 7
    python main.py simulation --symbol BTCUSDT --lookback-days 30 --date 2026-05-10

metrics
    Stylized-facts statistics (fat tails, volatility clustering, tail indices)
    for a recent window versus full history. Zero LLM calls, zero cost.

    python main.py metrics --symbol BTCUSDT --window 90 --full-window 365
    python main.py metrics --symbol BTCUSDT --provider-order yfinance,ccxt_kraken
    python main.py metrics --symbol BTCUSDT --source db --json-out metrics.json

evaluate
    Track record: scores stored simulation runs against what the market actually
    did. Reads persisted rows only — zero LLM calls.

    python main.py evaluate --symbol BTCUSDT --horizon 1
    python main.py evaluate --symbol BTCUSDT --all-runs --window 90
    python main.py evaluate --symbol BTCUSDT --json-out track.json

Optional flags (all commands)
-----------------------------
  --symbol SYMBOL          Trading pair, e.g. BTCUSDT, ETHUSDT  (default: settings.default_symbol)
  --date YYYY-MM-DD        Target date instead of today          (default: today)

report / simulation only:
  --lookback-days N        How many days of history to include   (default: settings.report_default_lookback_days)

report only:
  --formats md,pdf         Output formats, comma-separated       (default: md,pdf)
  --language CODE          Add a translated report, e.g. tr, de  (English always generated)
  --output-dir PATH        Override output directory             (default: settings.report_output_dir)
  --max-sources N          Max citation sources                  (default: settings.report_max_sources)
  --simulate               Also run the Phase 2 market simulation

Output artifacts (report command)
----------------------------------
  outputs/reports/{SYMBOL}/{DATE}/report.md
  outputs/reports/{SYMBOL}/{DATE}/report.pdf
  outputs/reports/{SYMBOL}/{DATE}/manifest.json
  outputs/reports/{SYMBOL}/{DATE}/charts/*.png
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import date, datetime
from typing import Sequence

from ai.agents.report_agent import ReportAgent
from ai.chains.crypto_analysis_chain import run_crypto_analysis_chain
from ai.chains.daily_report_chain import run_daily_report_chain
from ai.evaluation.track_record import DIRECTION_THRESHOLD_PCT
from ai.services.reporting.report_translation_service import ReportTranslationService
from core.config.settings import settings
from core.domain.reporting import DailyReportRequest
from infra.db.store import DataStore
from infra.reporting.markdown_renderer import MarkdownRenderer
from infra.reporting.pdf_renderer import PdfRenderer


DEFAULT_RECENT_WINDOW_DAYS = 90
DEFAULT_FULL_WINDOW_DAYS = 365


def _sep(char: str = "=", width: int = 68) -> None:
    print(char * width)


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the crypto analysis pipeline or generate a daily report."
    )
    subparsers = parser.add_subparsers(dest="command")

    analysis_parser = subparsers.add_parser(
        "analysis", help="Run the existing market analysis pipeline."
    )
    analysis_parser.add_argument("--symbol", default=settings.default_symbol)
    analysis_parser.add_argument("--days", type=int, default=settings.fetch_days)
    analysis_parser.add_argument("--date", type=_parse_date, default=date.today())

    report_parser = subparsers.add_parser(
        "report", help="Generate a daily Markdown/PDF financial report."
    )
    report_parser.add_argument("--symbol", default="BTCUSDT")
    report_parser.add_argument("--date", type=_parse_date, default=date.today())
    report_parser.add_argument(
        "--lookback-days", type=int, default=settings.report_default_lookback_days
    )
    report_parser.add_argument("--formats", default="md,pdf")
    report_parser.add_argument("--output-dir", default=settings.report_output_dir)
    report_parser.add_argument(
        "--max-sources", type=int, default=settings.report_max_sources
    )
    report_parser.add_argument(
        "--language",
        default="en",
        help="Report language code (e.g. en, tr, de). English is always generated; non-en adds a translated version.",
    )
    report_parser.add_argument(
        "--simulate",
        action="store_true",
        default=False,
        help="Run financial market simulation (personality agents, game theory, market maker).",
    )

    simulation_parser = subparsers.add_parser(
        "simulation", help="Run financial market simulation only (no full report)."
    )
    simulation_parser.add_argument("--symbol", default=settings.default_symbol)
    simulation_parser.add_argument("--date", type=_parse_date, default=date.today())
    simulation_parser.add_argument(
        "--lookback-days", type=int, default=settings.report_default_lookback_days
    )

    newspaper_parser = subparsers.add_parser(
        "newspaper",
        help="Fetch or create the day's multi-source newspaper (plan 014). "
        "Creating spends ~$0.06-0.10 (6 searches + 2 mini calls); reading is $0.",
    )
    newspaper_parser.add_argument("--symbol", default=settings.default_symbol)
    newspaper_parser.add_argument("--date", type=_parse_date, default=date.today())
    newspaper_parser.add_argument(
        "--no-create",
        action="store_true",
        help="Read-only: report the stored paper (or its absence) without searching. "
        "Past dates are always read-only — a paper researched today about a past "
        "date is hindsight (no-backfill rule).",
    )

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
        "--all-runs", action="store_true", default=False,
        help="Score every run, not just the latest of each day.",
    )
    evaluate_parser.add_argument("--json-out", default=None, help="Write the report as JSON.")

    weekly_parser = subparsers.add_parser(
        "weekly-report",
        help="Weekly evaluation digest: this week's daily verdicts scored day by day "
             "plus the week-level medium-term calls (zero LLM cost).",
    )
    weekly_parser.add_argument("--symbol", default=settings.default_symbol)
    weekly_parser.add_argument(
        "--week-ending", type=date.fromisoformat, default=None,
        help="Last day of the 7-day window, YYYY-MM-DD (default: yesterday, so the "
             "digest scores a fully closed week of next-day moves)",
    )
    weekly_parser.add_argument(
        "--threshold", type=float, default=None,
        help="UP/DOWN band edge in percent "
             f"(default: DIRECTION_THRESHOLD_PCT = {DIRECTION_THRESHOLD_PCT})",
    )
    weekly_parser.add_argument(
        "--md-out", default=None,
        help="Markdown output path (default: outputs/weekly/<SYMBOL>/week_<END>.md)",
    )
    weekly_parser.add_argument(
        "--narrative", action="store_true", default=False,
        help="Add the financial-expert weekly review prose — spends exactly ONE "
             "mini-class LLM call (~$0.01). Without it the report is $0.",
    )

    customer_parser = subparsers.add_parser(
        "customer-report",
        help="Customer behavioral report PDF from stored DB rows "
             "(1 narrative LLM call; +1 translation for tr/de; plan 011).",
    )
    customer_parser.add_argument("--symbol", default=settings.default_symbol)
    customer_parser.add_argument(
        "--language", choices=("en", "tr", "de"), default="en",
        help="Report language (default: %(default)s)",
    )
    customer_parser.add_argument(
        "--output-root", default=None,
        help="Root directory for artifacts (default: outputs/customer_reports)",
    )

    # Plan 015: the ledgered crowd.
    crowd_parser = subparsers.add_parser(
        "crowd",
        help="Run the ledgered 36-person crowd for one day or a replay range (plan 015). "
             "Papers are never created here: past days replay the paper stored on that day.",
    )
    crowd_parser.add_argument("--symbol", default=settings.default_symbol)
    crowd_parser.add_argument("--date", type=_parse_date, default=date.today())
    crowd_parser.add_argument("--replay-from", type=_parse_date, default=None,
                              help="First day of a replay range (inclusive). Requires --replay-to.")
    crowd_parser.add_argument("--replay-to", type=_parse_date, default=None,
                              help="Last day of a replay range (inclusive).")
    crowd_parser.add_argument("--population", default="btc-v1",
                              help="Population id; minted on first use (default: %(default)s)")
    crowd_parser.add_argument("--seed", type=int, default=42)
    crowd_parser.add_argument("--skip-if-exists", action="store_true",
                              help="Skip days that already have a crowd run for this population.")

    crowd_day_parser = subparsers.add_parser(
        "crowd-day",
        help="Print one stored crowd day in full: numbers, the analyst note, every person "
             "(zero LLM cost).",
    )
    crowd_day_parser.add_argument("--symbol", default=settings.default_symbol)
    crowd_day_parser.add_argument("--date", type=_parse_date, default=date.today())
    crowd_day_parser.add_argument("--population", default="btc-v1")
    crowd_day_parser.add_argument("--journals", action="store_true",
                                  help="Also print every person's journal line.")

    crowd_eval_parser = subparsers.add_parser(
        "crowd-evaluate",
        help="Score stored crowd runs: cohort P&L, market-maker book, activity vs realized "
             "moves, verdict with denominator (zero LLM cost).",
    )
    crowd_eval_parser.add_argument("--symbol", default=settings.default_symbol)
    crowd_eval_parser.add_argument("--population", default="btc-v1")

    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    args_list = list(argv) if argv is not None else None
    if args_list is None:
        import sys

        args_list = sys.argv[1:]
    if not args_list or args_list[0] not in {
        "analysis", "report", "simulation", "newspaper", "metrics", "evaluate",
        "weekly-report", "customer-report", "crowd", "crowd-evaluate", "crowd-day",
    }:
        args_list = ["analysis", *args_list]
    return build_parser().parse_args(args_list)


async def handle_analysis_command(
    args: argparse.Namespace,
    store: DataStore | None = None,
    analysis_runner=run_crypto_analysis_chain,
) -> dict:
    start_ts = time.time()
    store = store or DataStore()
    await store.initialize()

    result = await analysis_runner(
        symbol=args.symbol,
        days=args.days,
        end_date=args.date,
        store=store,
    )
    prices = result["prices"]
    sentiments = result["sentiments"]
    warnings = result.get("warnings", [])

    _sep()
    print("  MARKET ANALYSIS")
    _sep()
    print(f"  Symbol : {args.symbol}")
    print(f"  Days   : {args.days}")
    print(f"  To     : {args.date}")
    _sep("-")

    print(
        f"\n{'Date':<12} {'Close':>12} {'Chg%':>7} {'Vol M':>10} {'High':>12} {'Low':>12}"
    )
    _sep("-")
    for price in prices:
        sign = "+" if price.price_change_pct >= 0 else ""
        print(
            f"{str(price.date):<12} {price.close:>12,.2f} {sign}{price.price_change_pct:>6.2f}% "
            f"{price.volume / 1e6:>10,.1f} "
            f"{price.high:>12,.2f} {price.low:>12,.2f}"
        )

    print(
        f"\n{'Date':<12} {'Pol':>6} {'Fed':>6} {'Trd':>6} {'BTC':>6} {'All':>6}"
    )
    _sep("-")
    for sentiment in sentiments:
        print(
            f"{str(sentiment.date):<12} {sentiment.politics_sentiment:>+6.2f} {sentiment.fed_sentiment:>+6.2f} "
            f"{sentiment.trader_sentiment:>+6.2f} {sentiment.bitcoin_sentiment:>+6.2f} "
            f"{sentiment.overall_sentiment:>+6.2f}"
        )

    if warnings:
        print("\n  Warnings:")
        for warning in warnings:
            print(f"  - {warning}")

    elapsed = time.time() - start_ts
    _sep()
    print(
        f"  Done in {elapsed:.1f}s  |  {len(prices)} price days  |  {len(sentiments)} sentiment days"
    )
    _sep()
    return result


async def handle_report_command(
    args: argparse.Namespace,
    store: DataStore | None = None,
    report_agent: ReportAgent | None = None,
    analysis_runner=run_crypto_analysis_chain,
):
    request = DailyReportRequest(
        symbol=args.symbol,
        report_date=args.date,
        lookback_days=args.lookback_days,
        formats=[item.strip() for item in args.formats.split(",") if item.strip()],
        output_dir=args.output_dir,
        max_sources=args.max_sources,
    )

    store = store or DataStore()
    await store.initialize()
    simulate = getattr(args, "simulate", False)
    report = await run_daily_report_chain(
        request=request,
        store=store,
        report_agent=report_agent,
        analysis_runner=analysis_runner,
        simulate=simulate,
    )

    # ── Optional translation pass ──────────────────────────────────────────────
    lang = getattr(args, "language", "en").strip().lower()
    if lang and lang != "en":
        output_dir_path = report.markdown_path.parent if report.markdown_path else None
        if output_dir_path is None and report.pdf_path:
            output_dir_path = report.pdf_path.parent
        if output_dir_path is not None:
            translation_svc = ReportTranslationService()
            translated = await translation_svc.execute(
                prompt=json.dumps(
                    {"report": report.model_dump(mode="json"), "target_language": lang},
                    ensure_ascii=False,
                )
            )
            formats = [item.strip() for item in args.formats.split(",") if item.strip()]
            if "md" in formats:
                MarkdownRenderer().write(
                    translated, output_dir_path, filename=f"report_{lang}.md"
                )
                print(f"  Translated MD : {output_dir_path / f'report_{lang}.md'}")
            if "pdf" in formats:
                PdfRenderer().write(
                    translated, output_dir_path, filename=f"report_{lang}.pdf"
                )
                print(f"  Translated PDF: {output_dir_path / f'report_{lang}.pdf'}")

    _sep()
    print("  DAILY REPORT GENERATED")
    _sep()
    print(f"  Symbol       : {report.request.symbol}")
    print(f"  Report date  : {report.request.report_date}")
    print(f"  Markdown     : {report.markdown_path or 'not requested'}")
    print(f"  PDF          : {report.pdf_path or 'not requested'}")
    print(f"  Manifest     : {report.manifest_path}")
    print(f"  Citations    : {len(report.citations)}")
    print(f"  Charts       : {len(report.charts)}")
    if report.simulation_result:
        sim = report.simulation_result
        _sep("-")
        print("  SIMULATION RESULT")
        _sep("-")
        print(f"  Short-term bias  : {sim.final_short_term_bias}")
        print(f"  Medium-term bias : {sim.final_medium_term_bias}")
        print(f"  Confidence       : {sim.final_confidence:.1%}")
        print(f"  Dominant emotion : {sim.market_pressure.dominant_emotion}")
        print(f"  Buy pressure     : {sim.market_pressure.total_buy_pressure:.1%}")
        print(f"  Sell pressure    : {sim.market_pressure.total_sell_pressure:.1%}")
        print(f"  Capital flow     : {sim.market_pressure.weighted_capital_flow:+.3f}")
        print(f"  Trap type        : {sim.game_theory.trap_type.value}")
        print(f"  MM short bias    : {sim.market_maker.short_term_bias}")
        print(f"  Risk warning     : {sim.risk_warning}")
        if sim.invalidation_condition:
            print(f"  Invalidation     : {sim.invalidation_condition}")
    if report.warnings:
        print("  Warnings:")
        for warning in report.warnings:
            print(f"  - {warning}")
    _sep()
    return report


async def handle_newspaper_command(args: argparse.Namespace, store: DataStore | None = None) -> None:
    """Fetch or create the day's multi-source newspaper (plan 014)."""
    from ai.chains.daily_newspaper_chain import get_or_create_daily_newspaper

    store = store or DataStore()
    await store.initialize()

    # Creation is forward-only: a paper "for" a past date would be researched on
    # today's web — hindsight, the exact leak the no-backfill rule prevents.
    create = not args.no_create and args.date == date.today()
    if not args.no_create and args.date != date.today():
        print(f"  NOTE: --date {args.date} is in the past — read-only (no-backfill rule).")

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


async def handle_simulation_command(args: argparse.Namespace, store: DataStore | None = None) -> None:
    """Run the financial simulation chain standalone (no full report)."""
    store = store or DataStore()
    await store.initialize()

    result_dict = await run_crypto_analysis_chain(
        symbol=args.symbol,
        days=args.lookback_days,
        end_date=args.date,
        store=store,
    )
    from ai.agents.report_agent import ReportAgent as _RA
    from ai.chains.daily_newspaper_chain import (
        digest_or_none,
        get_or_create_daily_newspaper,
    )
    from ai.chains.financial_simulation_chain import (
        FinancialSimulationChain,
        persist_simulation_result,
    )
    from core.domain.reporting import DailyReportRequest

    # Plan 014: the day's paper — created only for today (forward-only rule),
    # read from cache for past dates. A missing paper degrades honestly inside
    # the chain (newspaper_digest: null + a context warning), never blocks.
    paper = await get_or_create_daily_newspaper(
        args.symbol, args.date, store,
        create_if_missing=(args.date == date.today()),
    )

    request = DailyReportRequest(
        symbol=args.symbol,
        report_date=args.date,
        lookback_days=args.lookback_days,
    )
    snapshot = _RA.build_market_snapshot(request, result_dict)
    sim_chain = FinancialSimulationChain()
    sim = await sim_chain.run(snapshot, newspaper_digest=digest_or_none(paper))

    # Append to the run log before printing: the run has already been paid for, and
    # persist_simulation_result never raises — a failed write returns None.
    record = await persist_simulation_result(sim, store)

    _sep()
    print("  SIMULATION RESULT")
    _sep()
    print(f"  Symbol           : {sim.symbol}")
    print(f"  Date             : {sim.simulation_date}")
    print(f"  Short-term bias  : {sim.final_short_term_bias}")
    print(f"  Medium-term bias : {sim.final_medium_term_bias}")
    print(f"  Confidence       : {sim.final_confidence:.1%}")
    print(f"  Dominant emotion : {sim.market_pressure.dominant_emotion}")
    print(f"  Buy pressure     : {sim.market_pressure.total_buy_pressure:.1%}")
    print(f"  Sell pressure    : {sim.market_pressure.total_sell_pressure:.1%}")
    print(f"  Capital flow     : {sim.market_pressure.weighted_capital_flow:+.3f}")
    print(f"  Net bias         : {sim.market_pressure.net_market_bias}")
    _sep("-")
    print("  Game Theory")
    print(f"    Trap type      : {sim.game_theory.trap_type.value}")
    print(f"    Trap prob      : {sim.game_theory.trap_probability:.1%}")
    print(f"    Short bias     : {sim.game_theory.short_term_bias}")
    print(f"    Interpretation : {sim.game_theory.strategic_interpretation}")
    _sep("-")
    print("  Market Maker")
    print(f"    Short bias     : {sim.market_maker.short_term_bias}")
    print(f"    Crowded side   : {sim.market_maker.crowded_side}")
    print(f"    Strategy       : {sim.market_maker.preferred_strategy[:80]}")
    _sep("-")
    print("  Scenarios")
    for s in sim.scenarios.scenarios:
        print(f"    [{s.scenario_type.value.upper():10}] p={s.probability:.0%}  target={s.price_target_pct:+.1f}%  {s.key_catalyst}")
    _sep("-")
    print(f"  Risk warning     : {sim.risk_warning}")
    if sim.warnings:
        print("  Warnings:")
        for w in sim.warnings:
            print(f"  - {w}")
    _sep("-")
    if record is not None:
        print(f"  Stored run_id    : {record.run_id}")
    else:
        print("  Stored run_id    : NOT STORED — persistence failed (see logs above)")
    _sep()


async def _load_bars_from_provider(
    symbol: str, days: int, provider_order: list[str] | None
) -> tuple[list, str]:
    from datetime import timedelta

    from infra.services.providers.factory import create_price_provider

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
    from core.analytics import (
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
            json.dump(payload, handle, ensure_ascii=False, indent=2, default=str)
        print(f"  JSON written to {args.json_out}")


def _fmt_rate(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


async def handle_evaluate_command(args: argparse.Namespace) -> None:
    """Track record of stored simulation runs. Reads the DB only — zero cost."""
    from datetime import timedelta

    from ai.evaluation.track_record import evaluate_track_record
    from core.domain.evaluation import MIN_CREDIBLE_SAMPLE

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
            json.dump(report.model_dump(), handle, ensure_ascii=False, indent=2, default=str)
        print(f"  JSON written to {args.json_out}")


async def handle_weekly_report_command(args: argparse.Namespace) -> None:
    """Weekly evaluation digest. Reads the DB only — zero cost.

    The weekly process: the daily cron collects runs; this command scores the
    week. Default window ends *yesterday* so every next-day move in it has had a
    chance to realize; this week's medium-term (7-day) calls stay pending until
    next week's digest and are reported as such, never guessed.
    """
    from datetime import timedelta
    from pathlib import Path

    from ai.evaluation.weekly_digest import build_weekly_digest

    week_ending = args.week_ending or (date.today() - timedelta(days=1))

    store = DataStore()
    await store.initialize()
    simulations = await store.fetch_all_simulations(args.symbol)
    prices = await store.fetch_all_prices(args.symbol)

    if not simulations:
        print(f"No stored simulation runs for {args.symbol}. Run `main.py simulation` first.")
        return

    digest = build_weekly_digest(
        simulations=simulations,
        prices=prices,
        week_ending=week_ending,
        threshold_pct=args.threshold,
    )

    from ai.chains.weekly_report_chain import weekly_review_facts
    from ai.evaluation.track_record import evaluate_track_record

    try:
        cumulative = evaluate_track_record(simulations, prices)
    except Exception:
        cumulative = None

    # Facts are pure and $0 — they feed the behavioral-calls tables (MM/GT per
    # day, next-week scenarios) whether or not the narrative is paid for.
    facts = weekly_review_facts(digest, simulations, cumulative=cumulative)

    review = None
    if args.narrative:
        from ai.chains.weekly_report_chain import generate_weekly_review

        facts, review = await generate_weekly_review(
            store, digest, simulations, cumulative=cumulative
        )

    from ai.chains.weekly_report_chain import render_weekly_markdown

    markdown = render_weekly_markdown(digest, review, facts)
    week_move = (
        f"{digest.week_pct:+.2f}% ({digest.week_realized})"
        if digest.week_pct is not None
        else "pending (missing a close)"
    )
    calls_note = (
        "One narrative LLM call; every figure comes from the digest."
        if review is not None and not review.fallback
        else "Zero LLM calls."
    )

    md_path = Path(
        args.md_out
        or Path("outputs") / "weekly" / digest.symbol / f"week_{digest.week_end}.md"
    )
    md_path.parent.mkdir(parents=True, exist_ok=True)

    # A $0 digest-only run must not clobber a narrative report already on disk:
    # the narrative cost an LLM call and the digest numbers inside it are the
    # same ones this run just recomputed.
    keep_existing = (
        review is None
        and md_path.exists()
        and "## Weekly review" in md_path.read_text(encoding="utf-8")
    )
    pdf_path = None
    if not keep_existing:
        md_path.write_text(markdown, encoding="utf-8")
        # PDF alongside the MD — pure reportlab, $0. A failed render must not
        # sink the report that already exists on disk.
        try:
            from infra.reporting.weekly_pdf_renderer import WeeklyPdfRenderer

            pdf_path = WeeklyPdfRenderer().write_weekly(
                digest, review, md_path.parent, facts=facts
            )
        except Exception as exc:
            print(f"  WARNING: weekly PDF render failed ({exc!r}) — markdown still written")

    _sep()
    print("  WEEKLY EVALUATION DIGEST")
    _sep()
    print(f"  Symbol         : {digest.symbol}")
    print(f"  Week           : {digest.week_start} -> {digest.week_end}")
    print(f"  Days with runs : {len(digest.days)} of 7"
          + (f"  ({digest.n_missed_days} missed)" if digest.n_missed_days else ""))
    print(f"  Week move      : {week_move}")
    _sep("-")
    print(f"  {'Date':<12}{'short':>9}{'medium':>9}{'conf':>7}{'next-day':>16}{'hit':>5}")
    for row in digest.days:
        move = (
            f"{row.next_day_pct:+.2f}% {row.next_day_realized}"
            if row.next_day_pct is not None
            else "pending"
        )
        hit = "-" if row.short_hit is None else ("OK" if row.short_hit else "X")
        print(f"  {str(row.simulation_date):<12}{row.short_bias:>9}{row.medium_bias:>9}"
              f"{row.confidence:>7.0%}{move:>16}{hit:>5}")
    _sep("-")
    if digest.short_report and digest.short_report.n_evaluated:
        print(f"  Short-term this week : {_fmt_rate(digest.short_report.hit_rate)}"
              f" on {digest.short_report.n_evaluated} day(s)")
    else:
        print("  Short-term this week : nothing scoreable yet")
    if digest.medium_report and digest.medium_report.n_evaluated:
        print(f"  Medium-term (7d)     : {_fmt_rate(digest.medium_report.hit_rate)}"
              f" on {digest.medium_report.n_evaluated} day(s)")
    else:
        pending = (
            digest.medium_report.n_skipped_no_realized_price if digest.medium_report else 0
        )
        print(f"  Medium-term (7d)     : pending ({pending} call(s) resolve next week)")
    if review is not None:
        _sep("-")
        print("  WEEKLY REVIEW"
              + ("  (template fallback — LLM unavailable)" if review.fallback else ""))
        print(f"  {review.headline}")
        for item in review.watch_items:
            print(f"    watch: {item}")
    _sep("-")
    if keep_existing:
        print(f"  Existing report at {md_path} already has the narrative — kept as is.")
        print("  Re-run with --narrative to regenerate the review (1 LLM call).")
    else:
        print(f"  Markdown written to {md_path}")
        if pdf_path is not None:
            print(f"  PDF written to      {pdf_path}")
    print(f"  {calls_note} For informational purposes only. Not financial advice.")
    _sep()


async def handle_customer_report_command(
    args: argparse.Namespace, store: DataStore | None = None
) -> None:
    """Customer behavioral report PDF from stored rows (plan 011).

    $0 of simulation work — reads simulation_runs, prices and sentiments, then
    spends exactly one narrative LLM call (plus one translation call for tr/de;
    a failed translation ships English honestly).
    """
    from pathlib import Path

    from ai.chains.customer_report_chain import generate_customer_report

    store = store or DataStore()
    await store.initialize()

    output_root = Path(args.output_root) if args.output_root else None
    artifacts = await generate_customer_report(
        store, args.symbol, args.language, output_root=output_root
    )

    _sep()
    print("  CUSTOMER BEHAVIORAL REPORT")
    _sep()
    print(f"  Symbol         : {artifacts.symbol}")
    print(f"  Report date    : {artifacts.report_date.isoformat()}")
    print(f"  Language       : {artifacts.language}"
          + ("  (requested language unavailable — shipped English)"
             if artifacts.language != args.language else ""))
    print(f"  LLM calls      : {artifacts.llm_calls}")
    if artifacts.narrative_fallback:
        print("  NOTE: narrative service unavailable — deterministic template prose used.")
    print(f"  PDF            : {artifacts.pdf_path}")
    print(f"  Manifest       : {artifacts.manifest_path}")
    print(f"  Charts         : {len(artifacts.chart_paths)}")
    print("  For informational purposes only. Not financial advice.")
    _sep()


async def handle_crowd_command(args: argparse.Namespace, store: DataStore | None = None) -> int:
    """Run the ledgered crowd (plan 015) for one day or a replay range."""
    from datetime import timedelta

    from ai.chains.crowd_simulation_chain import run_crowd_day

    store = store or DataStore()
    await store.initialize()

    if (args.replay_from is None) != (args.replay_to is None):
        print("--replay-from and --replay-to must be given together")
        return 1
    if args.replay_from is not None:
        if args.replay_to >= date.today():
            print("replay range must end before today (today is a live run: use --date)")
            return 1
        days = [args.replay_from + timedelta(days=i) for i in range((args.replay_to - args.replay_from).days + 1)]
    else:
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
            f"trap={record.trap_side:14} cost=${record.cost_usd:.4f}{'' if stored else '  NOT STORED'}"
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
    store = DataStore()
    await store.initialize()
    runs = await store.fetch_crowd_runs(args.population, args.symbol, args.date, args.date)
    if not runs:
        print(f"No crowd run stored for {args.symbol} / {args.population} on {args.date}.")
        return 0
    run = runs[-1]  # newest run of the day
    days = await store.fetch_persona_days(run.run_id)
    market = run.payload.get("market", {})
    sentiment = run.payload.get("sentiment", {})
    narrative = run.payload.get("narrative") or {}

    _sep()
    print(f"  CROWD DAY  {run.symbol}  {run.simulation_date}  ({run.mode})   population={run.population_id}"
          f"{'   [' + str(len(runs)) + ' runs stored, newest shown]' if len(runs) > 1 else ''}")
    _sep()
    print(f"  Close {market.get('close')}   24h {market.get('price_change_24h_pct')}%   7d {market.get('price_change_7d_pct')}%   "
          f"RSI {market.get('rsi')}   vol {market.get('volatility')}% ({market.get('vol_regime')})")
    print(f"  Sentiment overall {sentiment.get('overall')}  trader {sentiment.get('trader')}  bitcoin {sentiment.get('bitcoin')}  "
          f"fed {sentiment.get('fed')}  politics {sentiment.get('politics')}")
    print(f"  Paper sections: {', '.join(run.payload.get('newspaper_sections_present') or []) or 'none'}")
    _sep("-")
    print(f"  Verdict {run.verdict.upper()}   net ${run.net_flow_usd:,.0f}   gross ${run.gross_flow_usd:,.0f}   "
          f"flow {run.flow_ratio * 100:+.2f}% of equity (margin {run.verdict_margin * 100:.0f}%)   activity {run.activity_ratio * 100:.2f}%")
    print(f"  Heads buy/sell/hold {run.heads_buy}/{run.heads_sell}/{run.heads_hold}   herding heads {run.headcount_herding}  capital {run.capital_herding}   "
          f"crowd equity ${run.crowd_equity_usd:,.0f}")
    mm = run.market_maker
    print(f"  Market-maker book: inventory {mm.inventory_btc:+.4f} BTC   cash ${mm.cash_usd:,.0f}   equity ${mm.equity_usd:,.0f}   fees ${mm.fee_income_usd:,.0f}")
    print(f"  Payoff matrix (trap side: {run.trap_side}):")
    for f in run.forced_flows:
        print(f"    {f.shock_pct:+.0f}%  forced sell ${f.forced_sell_usd:>12,.0f} ({f.n_forced_sellers:2} people)   forced buy ${f.forced_buy_usd:>12,.0f} ({f.n_forced_buyers:2} people)")
    print(f"  Calls {run.n_called}/{run.n_personas}  fallbacks {run.n_fallback}   cost ${run.cost_usd:.4f}")
    for w in run.warnings:
        print(f"  ! {w}")
    _sep("-")
    if narrative and not narrative.get("is_fallback"):
        print(f"  ANALYST NOTE  ({narrative.get('model', '')})")
        for label, key in (("Market maker", "market_maker_read"), ("Game theory", "game_theory_read"),
                           ("The crowd", "crowd_read"), ("What changed", "what_changed")):
            print(f"  {label}:")
            print(_wrap(narrative.get(key, "")))
        if narrative.get("watch_tomorrow"):
            print("  Watch tomorrow:")
            for cond in narrative["watch_tomorrow"]:
                print(_wrap("- " + cond))
        print(f"  {narrative.get('disclaimer', '')}")
    elif narrative:
        print(f"  ANALYST NOTE unavailable: {narrative.get('fallback_reason', '')}")
    else:
        print("  ANALYST NOTE: none stored for this day (written by runs after 2026-09-17).")
    _sep("-")
    print(f"  {'person':10}{'model':26}{'act':5}{'trigger':24}{'order $':>12}{'equity $':>13}{'pnl %':>8}  mood")
    for d in sorted(days, key=lambda x: (x.archetype, x.persona_code)):
        pnl = d.state_after.unrealized_pnl_pct
        print(f"  {d.persona_code:10}{d.model[:25]:26}{d.order.side.value:5}{d.decision.trigger[:23]:24}"
              f"{d.order.usd:>12,.0f}{d.state_after.equity_usd:>13,.0f}{(f'{pnl:+.1f}' if pnl is not None else 'n/a'):>8}  {d.state_after.mood}"
              f"{'  [fallback]' if d.decision.is_fallback else ''}")
        if args.journals and d.decision.journal:
            print(_wrap(d.decision.journal, indent="      > "))
    _sep()
    return 0


async def handle_crowd_evaluate_command(args: argparse.Namespace) -> int:
    """Score the stored crowd runs. Reads the DB only - zero cost."""
    from ai.evaluation.crowd_record import evaluate_crowd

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


async def main_async(argv: Sequence[str] | None = None):
    import os
    import sys as _sys

    # Windows consoles default to cp1252; stored journals and notes carry real
    # punctuation (narrow spaces, dashes). Never let a print kill a $0 command.
    for stream in (_sys.stdout, _sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - not a real console
            pass
    from dotenv import load_dotenv
    from langsmith import traceable, Client

    load_dotenv(override=True)

    client = Client()

    print("Project:", os.getenv("LANGSMITH_PROJECT"))
    print("Tracing:", os.getenv("LANGSMITH_TRACING"))
    print("Endpoint:", os.getenv("LANGSMITH_ENDPOINT"))
    print("API key exists:", bool(os.getenv("LANGSMITH_API_KEY")))
    
    args = parse_args(argv)
    if args.command == "report":
        return await handle_report_command(args)
    if args.command == "simulation":
        return await handle_simulation_command(args)
    if args.command == "newspaper":
        return await handle_newspaper_command(args)
    if args.command == "metrics":
        return await handle_metrics_command(args)
    if args.command == "evaluate":
        return await handle_evaluate_command(args)
    if args.command == "weekly-report":
        return await handle_weekly_report_command(args)
    if args.command == "customer-report":
        return await handle_customer_report_command(args)
    if args.command == "crowd":
        return await handle_crowd_command(args)
    if args.command == "crowd-evaluate":
        return await handle_crowd_evaluate_command(args)
    if args.command == "crowd-day":
        return await handle_crowd_day_command(args)
    return await handle_analysis_command(args)


if __name__ == "__main__":
    asyncio.run(main_async())
