"""
CLI entrypoint for analysis, report generation, and market simulation.

Commands
--------
analysis
    Price data → sentiment → XGBoost prediction printed to terminal.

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
    did, next to three baselines (XGBoost, always-UP, persistence) measured on
    the identical set of days. Reads persisted rows only — zero LLM calls.

    python main.py evaluate --symbol BTCUSDT --horizon 1
    python main.py evaluate --symbol BTCUSDT --all-runs --window 90
    python main.py evaluate --symbol BTCUSDT --all-engines --json-out track.json

engine-map
    Map today's market context onto the numeric engine's theta (plan 007):
    one cheap LLM call reads the context into four bounded signals, a pure
    deterministic mapping tilts the tuned default theta, and the result is
    scored next to the default. --signals bypasses the LLM entirely ($0).

    python main.py engine-map --symbol BTCUSDT
    python main.py engine-map --symbol BTCUSDT --signals "{\"crowd_excitement\": 0.8}"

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
from ai.ml.feature_engineering import FeatureEngineer
from ai.services.reporting.report_translation_service import ReportTranslationService
from core.config.settings import settings
from core.domain.reporting import DailyReportRequest
from infra.db.store import DataStore
from infra.reporting.markdown_renderer import MarkdownRenderer
from infra.reporting.pdf_renderer import PdfRenderer


DEFAULT_RECENT_WINDOW_DAYS = 90
DEFAULT_FULL_WINDOW_DAYS = 365
# Matches the 400-bar reference window the stylized-facts targets were measured on.
DEFAULT_ENGINE_REAL_WINDOW_DAYS = 400
# Calibration fetches extra closes so the walk-forward holdout stays disjoint
# from a ~400-bar calibration window (plan 009 D1).
DEFAULT_CALIBRATION_WINDOW_DAYS = 550
DEFAULT_CALIBRATION_HOLDOUT_DAYS = 150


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
        help="Track record of stored simulation runs vs baselines (zero LLM cost).",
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
             f"(default: FeatureEngineer.DIRECTION_THRESHOLD = {FeatureEngineer.DIRECTION_THRESHOLD})",
    )
    evaluate_parser.add_argument(
        "--all-runs", action="store_true", default=False,
        help="Score every run, not just the latest of each day.",
    )
    evaluate_parser.add_argument(
        "--engine", default=None,
        help="Pin a specific engine_version (default: the newest present).",
    )
    evaluate_parser.add_argument(
        "--all-engines", action="store_true", default=False,
        help="Mix all engine versions. Incomparable by construction — prints a warning.",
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
        "--engine", default=None,
        help="Pin a specific engine_version (default: the newest present).",
    )
    weekly_parser.add_argument(
        "--threshold", type=float, default=None,
        help="UP/DOWN band edge in percent "
             f"(default: FeatureEngineer.DIRECTION_THRESHOLD = {FeatureEngineer.DIRECTION_THRESHOLD})",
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

    engine_parser = subparsers.add_parser(
        "engine-realism",
        help="Score the numeric population engine vs real prices (zero LLM cost).",
    )
    engine_parser.add_argument("--symbol", default=settings.default_symbol)
    engine_parser.add_argument(
        "--steps", type=int, default=None,
        help="Engine steps per replication (default: EngineStructure default, 400)",
    )
    engine_parser.add_argument(
        "--replications", type=int, default=10,
        help="Independent seeded runs to average (default: %(default)s)",
    )
    engine_parser.add_argument(
        "--seed", type=int, default=42,
        help="Base seed; replication k uses seed+k (default: %(default)s)",
    )
    engine_parser.add_argument(
        "--window", type=int, default=DEFAULT_ENGINE_REAL_WINDOW_DAYS,
        help="Real-price window in days to score against (default: %(default)s)",
    )
    engine_parser.add_argument(
        "--source", choices=("provider", "db"), default="provider",
        help="Where to read real closes from (default: %(default)s)",
    )
    engine_parser.add_argument(
        "--provider-order", default=None,
        help="Comma-separated provider chain, e.g. yfinance,ccxt_kraken",
    )
    engine_parser.add_argument("--json-out", default=None, help="Write the report as JSON.")
    engine_parser.add_argument(
        "--params-file", default=None,
        help="Load theta from a JSON file (e.g. a calibration run's theta.json) "
             "instead of the tuned default.",
    )

    calibrate_parser = subparsers.add_parser(
        "engine-calibrate",
        help="GA-calibrate the population engine's theta against real prices "
             "(zero LLM cost; plan 009).",
    )
    calibrate_parser.add_argument("--symbol", default=settings.default_symbol)
    calibrate_parser.add_argument(
        "--window", type=int, default=DEFAULT_CALIBRATION_WINDOW_DAYS,
        help="Total real-price window in days (default: %(default)s)",
    )
    calibrate_parser.add_argument(
        "--holdout", type=int, default=DEFAULT_CALIBRATION_HOLDOUT_DAYS,
        help="Most recent closes reserved for the walk-forward gate "
             "(default: %(default)s)",
    )
    calibrate_parser.add_argument(
        "--generations", type=int, default=60,
        help="GA generations (default: %(default)s)",
    )
    calibrate_parser.add_argument(
        "--population", type=int, default=50,
        help="GA population size (default: %(default)s)",
    )
    calibrate_parser.add_argument(
        "--replications", type=int, default=10,
        help="Engine replications per theta evaluation (default: %(default)s)",
    )
    calibrate_parser.add_argument(
        "--steps", type=int, default=None,
        help="Engine steps per replication (default: EngineStructure default, 400)",
    )
    calibrate_parser.add_argument(
        "--seed", type=int, default=42,
        help="GA operator seed (default: %(default)s)",
    )
    calibrate_parser.add_argument(
        "--engine-seed", type=int, default=10_000,
        help="Base engine seed; replication k uses engine-seed+k; the holdout "
             "gate uses a disjoint fresh set (default: %(default)s)",
    )
    calibrate_parser.add_argument(
        "--source", choices=("provider", "db"), default="provider",
        help="Where to read real closes from (default: %(default)s)",
    )
    calibrate_parser.add_argument(
        "--provider-order", default=None,
        help="Comma-separated provider chain, e.g. yfinance,ccxt_kraken",
    )
    calibrate_parser.add_argument(
        "--out-dir", default="outputs/calibration",
        help="Run artifacts directory root (default: %(default)s)",
    )

    map_parser = subparsers.add_parser(
        "engine-map",
        help="Map today's context onto the engine's theta "
             "(one LLM call; $0 with --signals).",
    )
    map_parser.add_argument("--symbol", default=settings.default_symbol)
    map_parser.add_argument(
        "--steps", type=int, default=None,
        help="Engine steps per replication (default: EngineStructure default, 400)",
    )
    map_parser.add_argument(
        "--replications", type=int, default=10,
        help="Independent seeded runs to average (default: %(default)s)",
    )
    map_parser.add_argument(
        "--seed", type=int, default=42,
        help="Base seed; replication k uses seed+k (default: %(default)s)",
    )
    map_parser.add_argument(
        "--window", type=int, default=DEFAULT_ENGINE_REAL_WINDOW_DAYS,
        help="Real-price window in days for context stats + scoring "
             "(default: %(default)s)",
    )
    map_parser.add_argument(
        "--source", choices=("provider", "db"), default="provider",
        help="Where to read real prices from (default: %(default)s)",
    )
    map_parser.add_argument(
        "--provider-order", default=None,
        help="Comma-separated provider chain, e.g. yfinance,ccxt_kraken",
    )
    map_parser.add_argument(
        "--signals", default=None,
        help='JSON signals override, e.g. {"crowd_excitement": 0.5} — '
             "bypasses the LLM entirely ($0). Unspecified signals stay neutral.",
    )
    map_parser.add_argument("--json-out", default=None, help="Write the report as JSON.")

    forecast_parser = subparsers.add_parser(
        "engine-forecast",
        help="Daily numeric-engine forecast persisted to the run log "
             "($0 with --no-llm; plan 010).",
    )
    forecast_parser.add_argument("--symbol", default=settings.default_symbol)
    forecast_parser.add_argument(
        "--window", type=int, default=DEFAULT_ENGINE_REAL_WINDOW_DAYS,
        help="Real-price window in days for context stats (default: %(default)s)",
    )
    forecast_parser.add_argument(
        "--source", choices=("provider", "db"), default="db",
        help="Where to read real prices from (default: %(default)s — daily use)",
    )
    forecast_parser.add_argument(
        "--provider-order", default=None,
        help="Comma-separated provider chain, e.g. yfinance,ccxt_kraken",
    )
    forecast_parser.add_argument(
        "--replications", type=int, default=64,
        help="Independent seeded runs in the verdict distribution "
             "(default: %(default)s)",
    )
    forecast_parser.add_argument(
        "--steps", type=int, default=30,
        help="Engine steps per replication; 1 step ~ 1 day (default: %(default)s)",
    )
    forecast_parser.add_argument(
        "--no-llm", action="store_true",
        help="Skip the mapper call ($0): neutral signals on the base theta. "
             "Expect near-NEUTRAL verdicts — honest, not a bug.",
    )
    forecast_parser.add_argument(
        "--params-file", default=None,
        help="Explicit theta JSON override — bypasses the latest-MET-calibration "
             "lookup entirely.",
    )
    forecast_parser.add_argument(
        "--no-persist", action="store_true",
        help="Print the verdict without writing a simulation_runs row.",
    )
    forecast_parser.add_argument("--json-out", default=None, help="Write the result as JSON.")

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

    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    args_list = list(argv) if argv is not None else None
    if args_list is None:
        import sys

        args_list = sys.argv[1:]
    if not args_list or args_list[0] not in {
        "analysis", "report", "simulation", "newspaper", "metrics", "evaluate",
        "weekly-report", "engine-realism", "engine-map", "engine-calibrate",
        "engine-forecast", "customer-report",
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
    features = result["features"]
    prediction = result["prediction"]
    warnings = result.get("warnings", [])

    _sep()
    print("  MARKET ANALYSIS")
    _sep()
    print(f"  Symbol : {args.symbol}")
    print(f"  Days   : {args.days}")
    print(f"  To     : {args.date}")
    _sep("-")

    print(
        f"\n{'Date':<12} {'Close':>12} {'Chg%':>7} {'Vol M':>10} {'B/S':>6} {'High':>12} {'Low':>12}"
    )
    _sep("-")
    for price in prices:
        sign = "+" if price.price_change_pct >= 0 else ""
        print(
            f"{str(price.date):<12} {price.close:>12,.2f} {sign}{price.price_change_pct:>6.2f}% "
            f"{price.volume / 1e6:>10,.1f} {price.buy_sell_ratio:>6.3f} "
            f"{price.high:>12,.2f} {price.low:>12,.2f}"
        )

    print(
        f"\n{'Date':<12} {'Pol':>6} {'Fed':>6} {'Trd':>6} {'BTC':>6} {'All':>6} {'Dir':<8}"
    )
    _sep("-")
    for feature in features:
        direction = (
            feature.next_day_direction.value
            if feature.next_day_direction
            else "PREDICT"
        )
        print(
            f"{str(feature.date):<12} {feature.politics_sentiment:>+6.2f} {feature.fed_sentiment:>+6.2f} "
            f"{feature.trader_sentiment:>+6.2f} {feature.bitcoin_sentiment:>+6.2f} "
            f"{feature.overall_sentiment:>+6.2f} {direction:<8}"
        )

    _sep()
    print("  PREDICTION RESULT")
    _sep()
    print(f"  Date       : {prediction.prediction_date}")
    print(f"  Direction  : {prediction.predicted_direction.value}")
    print(f"  Confidence : {prediction.confidence:.1%}")
    print(f"  Explanation: {prediction.explanation}")

    print("\n  Top 10 Feature Importances:")
    top10 = sorted(
        prediction.feature_importance.items(), key=lambda item: item[1], reverse=True
    )[:10]
    for index, (name, importance) in enumerate(top10, start=1):
        bar = "#" * int(importance * 40)
        print(f"  {index:2}. {name:<30} {importance:.4f}  {bar}")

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
        print(f"  Engine version   : {record.engine_version}")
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


async def handle_engine_realism_command(args: argparse.Namespace) -> None:
    """Score the M2 numeric population engine against real prices.

    Zero LLM calls, zero cost — the engine is pure numpy and the closes come
    through the same free path as ``metrics``. This report is where plan 006's
    exit criterion (excess kurtosis > 0, positive abs-return ACF at lags 1–20)
    is judged; it is deliberately never asserted in a unit test.
    """
    from ai.engine import EngineParams, realism, replicate

    provider_order = (
        [p.strip() for p in args.provider_order.split(",") if p.strip()]
        if args.provider_order
        else None
    )
    if args.source == "db":
        closes, source_name = await _load_closes_from_db(args.symbol, args.window)
    else:
        closes, source_name = await _load_closes_from_provider(
            args.symbol, args.window, provider_order
        )
    if len(closes) < 2:
        print(f"No usable price history for {args.symbol} from {source_name}.")
        return

    params_file = getattr(args, "params_file", None)
    if params_file:
        from pathlib import Path

        try:
            params = EngineParams.model_validate_json(
                Path(params_file).read_text(encoding="utf-8")
            )
        except (OSError, ValueError) as exc:
            print(f"Could not load --params-file {params_file}: {exc}")
            return
        theta_source = params_file
    else:
        params = EngineParams()
        theta_source = "tuned default (plan 006)"
    seeds = [args.seed + k for k in range(args.replications)]
    results = replicate(params, seeds=seeds, steps=args.steps)
    report = realism(results, closes)

    def _mean_metric(name: str) -> float | None:
        values = [getattr(m, name) for m in report.model_reports]
        present = [v for v in values if v is not None]
        return sum(present) / len(present) if present else None

    _sep()
    print("  ENGINE REALISM — plan 006 exit-criterion report")
    _sep()
    print(f"  Symbol (real)    : {args.symbol}  ({source_name}, {len(closes)} closes)")
    print(f"  Theta source     : {theta_source}")
    print(f"  Replications     : {len(results)}  (seeds {seeds[0]}..{seeds[-1]})")
    print(f"  Steps per run    : {results[0].steps}")
    mean_elapsed = sum(r.elapsed_ms for r in results) / len(results)
    print(f"  Engine speed     : {mean_elapsed:.1f} ms/run")
    _sep("-")
    print(f"  {'Metric':<28}{'engine (mean)':>16}{'real':>12}")
    _sep("-")
    metric_rows = [
        ("std_return (daily sigma)", "std_return", 5),
        ("excess_kurtosis", "excess_kurtosis", 3),
        ("acf_return_1", "acf_return_1", 3),
        ("acf_abs_1", "acf_abs_1", 3),
        ("acf_abs_5", "acf_abs_5", 3),
        ("acf_abs_10", "acf_abs_10", 3),
        ("acf_abs_20", "acf_abs_20", 3),
        ("volatility_clustering", "volatility_clustering_score", 3),
        ("hill_right (pump tail)", "hill_right", 3),
        ("hill_left (crash tail)", "hill_left", 3),
    ]
    for label, name, digits in metric_rows:
        print(
            f"  {label:<28}{_fmt_metric(_mean_metric(name), digits):>16}"
            f"{_fmt_metric(getattr(report.real_report, name), digits):>12}"
        )
    _sep("-")
    print(f"  Realism distance (mean)      : {report.mean_distance:.4f}"
          f"   [0 = identical fingerprint]")
    worst = sorted(
        (c for d in report.distances for c in d.contributions),
        key=lambda c: c.contribution,
        reverse=True,
    )
    seen: set[str] = set()
    print("  Largest gap contributors:")
    for c in worst:
        if c.metric in seen:
            continue
        seen.add(c.metric)
        print(f"    {c.metric:<24} engine={c.model_value:<10.4f} "
              f"real={c.real_value:<10.4f} contrib={c.contribution:.4f}")
        if len(seen) == 3:
            break
    _sep("-")
    kurtosis_ok = (
        report.mean_excess_kurtosis is not None and report.mean_excess_kurtosis > 0
    )
    acf_values = list(report.mean_acf_abs.values())
    acf_ok = all(v is not None and v > 0 for v in acf_values)
    print(f"  Exit criterion — excess kurtosis > 0        : "
          f"{'MET' if kurtosis_ok else 'NOT MET'}"
          f"  (mean {_fmt_metric(report.mean_excess_kurtosis, 3)})")
    print(f"  Exit criterion — abs-ACF > 0 at lags 1/5/10/20: "
          f"{'MET' if acf_ok else 'NOT MET'}")
    if not (kurtosis_ok and acf_ok):
        print("  NOT MET is an honest result, not a bug — iterate on "
              "imitation_strength / herding_threshold (plan 006 §8).")
    _sep()
    print("  Zero LLM calls. For informational purposes only. Not financial advice.")
    _sep()

    if args.json_out:
        payload = {
            "symbol": args.symbol,
            "source": source_name,
            "closes_loaded": len(closes),
            "replications": len(results),
            "steps": results[0].steps,
            "seeds": seeds,
            "params": params.model_dump(),
            "report": report.model_dump(),
        }
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, default=str)
        print(f"  JSON written to {args.json_out}")


async def handle_engine_calibrate_command(
    args: argparse.Namespace, store: DataStore | None = None
) -> None:
    """GA-calibrate the engine's theta against real prices (plan 009).

    Zero LLM calls, zero cost — the GA is pure numpy and the closes come
    through the same free path as ``engine-realism``. The M3 exit criterion
    (calibrated theta beats the tuned default *out-of-sample*) is judged here;
    it is deliberately never asserted in a unit test. All file I/O lives in
    this handler — the calibration package itself does none (plan 009 §2).
    The finished run is additionally persisted to the append-only
    ``calibration_runs`` log (plan 010); the file artifacts stay primary, so a
    DB outage never loses a run.
    """
    from pathlib import Path

    from ai.engine import EngineParams
    from ai.engine.calibration import (
        HOLDOUT_SEED_OFFSET,
        GAConfig,
        calibrate,
        gene_deltas,
        split_windows,
        walk_forward_check,
    )

    provider_order = (
        [p.strip() for p in args.provider_order.split(",") if p.strip()]
        if args.provider_order
        else None
    )
    if args.source == "db":
        closes, source_name = await _load_closes_from_db(args.symbol, args.window)
    else:
        closes, source_name = await _load_closes_from_provider(
            args.symbol, args.window, provider_order
        )

    try:
        window_a, window_b = split_windows(closes, args.holdout)
    except ValueError as exc:
        print(f"Cannot calibrate {args.symbol} from {source_name}: {exc}")
        return

    try:
        config = GAConfig(
            population_size=args.population,
            generations=args.generations,
            replications=args.replications,
            steps=args.steps,
        )
    except ValueError as exc:
        print(f"Invalid GA configuration: {exc}")
        return

    generated_at = datetime.now()
    run_dir = Path(args.out_dir) / f"{args.symbol}_{generated_at:%Y%m%d_%H%M%S}"
    run_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = run_dir / "generations.jsonl"

    _sep()
    print("  ENGINE CALIBRATION — plan 009 GA (M3)")
    _sep()
    print(f"  Symbol (real)    : {args.symbol}  ({source_name}, {len(closes)} closes)")
    print(f"  Windows          : A={len(window_a)} closes (calibration)  "
          f"B={len(window_b)} closes (holdout, most recent)")
    print(f"  GA               : pop {config.population_size}  "
          f"gens {config.generations}  tournament k={config.tournament_k}  "
          f"crossover {config.crossover_rate}  mutation {config.mutation_rate}  "
          f"elitism {config.elite_count}")
    print(f"  Fitness          : mean stylized-facts distance over "
          f"{config.replications} replications (engine seeds "
          f"{args.engine_seed}..{args.engine_seed + config.replications - 1})")
    print(f"  Run directory    : {run_dir}")
    _sep("-")

    started = time.perf_counter()

    def _on_generation(record) -> None:
        with open(jsonl_path, "a", encoding="utf-8") as handle:
            handle.write(record.model_dump_json() + "\n")
        print(f"  gen {record.generation + 1:>3}/{config.generations}  "
              f"best {record.best_fitness:.4f}  mean {record.mean_fitness:.4f}  "
              f"engine runs {record.evaluations}")

    result = calibrate(
        window_a,
        config=config,
        ga_seed=args.seed,
        engine_seed=args.engine_seed,
        on_generation=_on_generation,
    )

    in_sample_seeds = [args.engine_seed + k for k in range(config.replications)]
    walk_forward = walk_forward_check(
        result.best_params,
        EngineParams(),
        window_a,
        window_b,
        holdout_seed_base=args.engine_seed + HOLDOUT_SEED_OFFSET,
        in_sample_seeds=in_sample_seeds,
        steps=config.steps,
    )
    elapsed_s = time.perf_counter() - started
    verdict = "MET" if walk_forward.beats_default_out_of_sample else "NOT MET"
    deltas = gene_deltas(result.best_params)
    moved = [d for d in deltas if abs(d.delta) > 1e-9]

    theta_path = run_dir / "theta.json"
    theta_path.write_text(
        result.best_params.model_dump_json(indent=2), encoding="utf-8"
    )
    payload = {
        "symbol": args.symbol,
        "source": source_name,
        "generated_at": generated_at.isoformat(),
        "window": args.window,
        "holdout": args.holdout,
        "closes_loaded": len(closes),
        "elapsed_seconds": elapsed_s,
        "config": config.model_dump(),
        "ga_seed": args.seed,
        "engine_seed": args.engine_seed,
        "best_fitness": result.best_fitness,
        "default_fitness": result.default_fitness,
        "best_params": result.best_params.model_dump(),
        "gene_deltas": [d.model_dump() for d in deltas],
        "walk_forward": walk_forward.model_dump(),
        "verdict": verdict,
    }
    result_path = run_dir / "result.json"
    with open(result_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, default=str)

    from ai.chains.calibration_persistence import (
        calibration_payload_to_record,
        persist_calibration_run,
    )

    db_record = None
    try:
        record = calibration_payload_to_record(payload, run_dir=run_dir.name)
        if store is None:
            store = DataStore()
            await store.initialize()
        db_record = await persist_calibration_run(record, store)
    except Exception as exc:  # never let persistence sink a finished GA run
        print(f"  (calibration db persist skipped: {exc!r})")

    _sep("-")
    print(f"  Elapsed          : {elapsed_s:.1f}s "
          f"({elapsed_s / config.generations:.2f}s/generation)")
    print(f"  {'':<24}{'calibrated':>14}{'default':>14}")
    print(f"  {'in-sample (A)':<24}"
          f"{walk_forward.calibrated_in_sample.fitness:>14.4f}"
          f"{walk_forward.default_in_sample.fitness:>14.4f}")
    print(f"  {'out-of-sample (B)':<24}"
          f"{walk_forward.calibrated_out_of_sample.fitness:>14.4f}"
          f"{walk_forward.default_out_of_sample.fitness:>14.4f}")
    _sep("-")
    print(f"  Genes moved      : {len(moved)}/{len(deltas)}")
    for d in sorted(moved, key=lambda d: abs(d.delta), reverse=True)[:5]:
        print(f"    {d.name:<38} {d.default:>10.4f} -> {d.calibrated:>10.4f}")
    _sep("-")
    print(f"  Exit criterion (M3) — calibrated theta beats default "
          f"out-of-sample: {verdict}")
    if verdict == "NOT MET":
        print("  NOT MET is an honest result, not a bug — the calibrated theta "
              "overfits window A / its seeds (plan 009 risks).")
    print(f"  Artifacts        : {result_path}")
    print(f"                     {theta_path}  "
          f"(use with: engine-realism --params-file)")
    if db_record is not None:
        print(f"  DB row           : calibration_runs {db_record.run_id}")
    else:
        print("  DB row           : persist failed — artifacts on disk are the "
              "record of this run")
    _sep()
    print("  Zero LLM calls. For informational purposes only. Not financial advice.")
    _sep()


def _bars_to_daily_prices(bars: list) -> list:
    """Daily OHLCV bars → DailyPrice rows (PriceAgent's neutral-default rules)."""
    from core.domain.entities import DailyPrice

    prices = []
    for bar in bars:
        opening = bar.open
        prices.append(
            DailyPrice(
                date=bar.timestamp.date(),
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                buy_volume=(
                    bar.buy_volume if bar.buy_volume is not None else bar.volume / 2.0
                ),
                sell_volume=(
                    bar.sell_volume if bar.sell_volume is not None else bar.volume / 2.0
                ),
                price_change_pct=(
                    ((bar.close - opening) / opening) * 100 if opening > 0 else 0.0
                ),
                volatility=(
                    ((bar.high - bar.low) / opening) * 100 if opening > 0 else 0.0
                ),
                buy_sell_ratio=(
                    bar.buy_sell_ratio if bar.buy_sell_ratio is not None else 1.0
                ),
            )
        )
    return prices


async def _load_prices_from_db(
    symbol: str, days: int, store: DataStore | None = None
) -> tuple[list, str]:
    from datetime import timedelta

    store = store or DataStore()
    await store.initialize()
    end = date.today()
    prices = await store.fetch_prices(symbol, end - timedelta(days=days), end)
    return sorted(prices, key=lambda p: p.date), "database"


async def _load_engine_map_extras(
    symbol: str, store: DataStore | None = None
) -> tuple[list, list]:
    """Best-effort read of persisted sentiment/news rows ($0, optional).

    The mapper context degrades to neutral sentiment and no headlines when the
    DB is unreachable — a worse read for the LLM, never a crash.
    """
    from datetime import timedelta

    try:
        store = store or DataStore()
        await store.initialize()
        end = date.today()
        start = end - timedelta(days=8)
        sentiments = await store.fetch_sentiments(symbol, start, end)
        news = await store.fetch_news(symbol, start, end)
        return sentiments, news
    except Exception as exc:  # noqa: BLE001 — context is best-effort by design
        print(f"  Note: persisted sentiment/news unavailable ({exc!r}); "
              f"context degrades to neutral.")
        return [], []


async def _load_todays_ml_prediction(
    symbol: str, target_date: date, store: DataStore | None = None
) -> tuple[object | None, str | None]:
    """The day's real XGBoost call, read back off the LLM-chain run row.

    The engine trains no model of its own, and re-running the analysis chain to
    get a prediction would cost real news/sentiment money. The daily runner
    already runs the LLM chain before the engine step, and that row echoes the
    day's prediction — so the honest source is the row, not a fresh default.

    Returns ``(PredictionResult | None, ml_source | None)``. ``None`` when no
    same-day LLM-chain row exists (or none of them carries a prediction): the
    caller stores NULL rather than inventing a NEUTRAL. ``engine-numeric-*`` rows
    are excluded — they echo this same value and would be a circular source.
    """
    from core.domain.entities import PredictionResult, PriceDirection

    try:
        store = store or DataStore()
        await store.initialize()
        rows = await store.fetch_simulations(symbol, target_date, target_date)
    except Exception as exc:  # noqa: BLE001 — best-effort enrichment, never fatal
        print(f"  Note: same-day ML prediction unavailable ({exc!r}); "
              f"the forecast row will store NULL.")
        return None, None

    candidates = [
        r for r in rows
        if not r.engine_version.startswith("engine-numeric")
        and r.ml_prediction is not None
    ]
    if not candidates:
        return None, None

    latest = max(candidates, key=lambda r: r.generated_at)
    try:
        direction = PriceDirection(latest.ml_prediction.strip().upper())
    except ValueError:
        return None, None

    prediction = PredictionResult(
        prediction_date=latest.simulation_date,
        predicted_direction=direction,
        confidence=latest.ml_confidence if latest.ml_confidence is not None else 0.0,
        feature_importance={},
        explanation=(
            f"Echoed from simulation_runs {latest.run_id} "
            f"(engine {latest.engine_version})."
        ),
    )
    return prediction, f"simulation_run:{latest.run_id}"


async def _build_engine_map_context(
    args: argparse.Namespace,
    provider_order: list[str] | None,
    store: DataStore | None = None,
    prediction: object | None = None,
) -> tuple:
    """Assemble a $0 SimulationContext from real prices + persisted rows.

    Reuses the exact WS4 enrichment path (`build_simulation_context`), so the
    mapper sees the same field semantics as the daily simulation chain.
    Returns (context, closes, source_name). An injected ``store`` lets the
    Streamlit app run this on its own NullPool engine (plan 008 D3).

    ``prediction`` is the day's real XGBoost call. Passing it matters twice: the
    mapper LLM reads a true quant signal instead of an invented NEUTRAL, and the
    caller has a value worth echoing onto the persisted row.
    """
    from ai.chains.financial_simulation_chain import build_simulation_context
    from core.domain.reporting import MarketSnapshot
    from utils.symbols import symbol_to_asset

    if args.source == "db":
        prices, source_name = await _load_prices_from_db(
            args.symbol, args.window, store=store
        )
    else:
        bars, source_name = await _load_bars_from_provider(
            args.symbol, args.window, provider_order
        )
        prices = _bars_to_daily_prices(bars)

    sentiments, news = await _load_engine_map_extras(args.symbol, store=store)
    snapshot = MarketSnapshot(
        symbol=args.symbol,
        asset=symbol_to_asset(args.symbol),
        report_date=date.today(),
        lookback_days=args.window,
        prices=prices,
        news=news,
        sentiments=sentiments,
        latest_price=prices[-1] if prices else None,
        previous_price=prices[-2] if len(prices) > 1 else None,
        latest_sentiment=sentiments[-1] if sentiments else None,
        prediction=prediction,
    )
    context = build_simulation_context(snapshot)
    return context, [p.close for p in prices], source_name


def _engine_gene_deltas(mapped, default) -> list[tuple[str, object, object]]:
    """Genes where the mapped theta differs from the default (name, from, to)."""
    deltas: list[tuple[str, object, object]] = []
    for name, default_value in default.model_dump().items():
        mapped_value = getattr(mapped, name)
        if isinstance(default_value, list):
            if any(
                abs(float(a) - float(b)) > 1e-12
                for a, b in zip(mapped_value, default_value)
            ):
                deltas.append((name, default_value, mapped_value))
        elif abs(float(mapped_value) - float(default_value)) > 1e-12:
            deltas.append((name, float(default_value), float(mapped_value)))
    return deltas


async def handle_engine_map_command(args: argparse.Namespace) -> None:
    """Context → signals → tilted theta, scored next to the default (plan 007).

    With --signals: fully offline, $0, zero LLM calls. Without: exactly one
    LLM call (the mapper). The engine itself is zero-LLM either way.
    """
    from ai.engine import EngineParams, realism, replicate
    from ai.engine.parameter_mapping import signals_to_params
    from ai.schemas.simulation.engine_mapping import (
        EngineParameterSignals,
        MappedEngineParams,
    )

    provider_order = (
        [p.strip() for p in args.provider_order.split(",") if p.strip()]
        if args.provider_order
        else None
    )

    context = None
    if args.signals is not None:
        try:
            signals = EngineParameterSignals(**json.loads(args.signals))
        except Exception as exc:  # noqa: BLE001 — user input, report and stop
            print(f"Invalid --signals payload: {exc}")
            return
        if args.source == "db":
            closes, source_name = await _load_closes_from_db(args.symbol, args.window)
        else:
            closes, source_name = await _load_closes_from_provider(
                args.symbol, args.window, provider_order
            )
        mapped = MappedEngineParams(
            params=signals_to_params(signals), signals=signals, fallback=False
        )
        llm_calls = 0
    else:
        context, closes, source_name = await _build_engine_map_context(
            args, provider_order
        )
        if len(closes) < 2:
            print(f"No usable price history for {args.symbol} from {source_name}.")
            return
        from ai.agents.simulation.engine_mapper_agent import EngineParameterMapperAgent

        mapped = await EngineParameterMapperAgent().run(context)
        llm_calls = 1

    if len(closes) < 2:
        print(f"No usable price history for {args.symbol} from {source_name}.")
        return

    default_params = EngineParams()
    seeds = [args.seed + k for k in range(args.replications)]
    mapped_report = realism(
        replicate(mapped.params, seeds=seeds, steps=args.steps), closes
    )
    default_report = realism(
        replicate(default_params, seeds=seeds, steps=args.steps), closes
    )

    def _mean_metric(report, name: str) -> float | None:
        values = [getattr(m, name) for m in report.model_reports]
        present = [v for v in values if v is not None]
        return sum(present) / len(present) if present else None

    _sep()
    print("  ENGINE PARAMETER MAP - plan 007 (context -> theta)")
    _sep()
    print(f"  Symbol (real)    : {args.symbol}  ({source_name}, {len(closes)} closes)")
    print(f"  Replications     : {args.replications}  (seeds {seeds[0]}..{seeds[-1]})")
    print(f"  Signal source    : "
          f"{'--signals override ($0, no LLM)' if llm_calls == 0 else 'LLM mapper (1 call)'}")
    if mapped.fallback:
        print("  Fallback         : YES — mapper failed, running the default theta")
    _sep("-")
    print("  Signals")
    print(f"    crowd_excitement : {mapped.signals.crowd_excitement:+.2f}")
    print(f"    directional_bias : {mapped.signals.directional_bias:+.2f}")
    print(f"    news_shock       : {mapped.signals.news_shock:.2f}")
    print(f"    uncertainty      : {mapped.signals.uncertainty:.2f}")
    if mapped.signals.rationale:
        print(f"  Rationale: {mapped.signals.rationale}")
    _sep("-")
    deltas = _engine_gene_deltas(mapped.params, default_params)
    if deltas:
        print("  Gene deltas (default -> mapped)")
        for name, from_value, to_value in deltas:
            print(f"    {name:<22} {from_value:<10.4f} -> {to_value:.4f}")
    else:
        print("  Gene deltas: none - neutral signals, mapped theta == default theta")
    _sep("-")
    print(f"  {'Metric':<28}{'mapped':>12}{'default':>12}{'real':>12}")
    _sep("-")
    metric_rows = [
        ("std_return (daily sigma)", "std_return", 5),
        ("excess_kurtosis", "excess_kurtosis", 3),
        ("acf_abs_1", "acf_abs_1", 3),
        ("acf_abs_5", "acf_abs_5", 3),
        ("acf_abs_10", "acf_abs_10", 3),
        ("acf_abs_20", "acf_abs_20", 3),
        ("hill_left (crash tail)", "hill_left", 3),
    ]
    for label, name, digits in metric_rows:
        print(
            f"  {label:<28}"
            f"{_fmt_metric(_mean_metric(mapped_report, name), digits):>12}"
            f"{_fmt_metric(_mean_metric(default_report, name), digits):>12}"
            f"{_fmt_metric(getattr(mapped_report.real_report, name), digits):>12}"
        )
    _sep("-")
    print(f"  Realism distance : mapped {mapped_report.mean_distance:.4f}   "
          f"default {default_report.mean_distance:.4f}   [0 = identical]")
    _sep()
    print(f"  LLM calls this run: {llm_calls}. "
          f"For informational purposes only. Not financial advice.")
    _sep()

    if args.json_out:
        payload = {
            "symbol": args.symbol,
            "source": source_name,
            "closes_loaded": len(closes),
            "replications": args.replications,
            "seeds": seeds,
            "llm_calls": llm_calls,
            "signals": mapped.signals.model_dump(),
            "fallback": mapped.fallback,
            "mapped_params": mapped.params.model_dump(),
            "default_params": default_params.model_dump(),
            "mapped_report": mapped_report.model_dump(),
            "default_report": default_report.model_dump(),
        }
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, default=str)
        print(f"  JSON written to {args.json_out}")


async def handle_engine_forecast_command(
    args: argparse.Namespace, store: DataStore | None = None
) -> None:
    """Daily numeric-engine forecast persisted to the run log (plan 010).

    theta selection order: --params-file (explicit override) → latest MET
    calibration from `calibration_runs` → tuned default (recorded honestly as
    `default-theta`). With --no-llm the run is $0; otherwise the mapper spends
    exactly one call (~$0.005) tilting the base theta with today's signals.
    """
    from pathlib import Path

    from ai.chains.engine_forecast_chain import (
        ENGINE_FORECAST_VERSION,
        persist_engine_forecast,
        run_engine_forecast,
    )
    from ai.engine import EngineParams

    provider_order = (
        [p.strip() for p in args.provider_order.split(",") if p.strip()]
        if args.provider_order
        else None
    )

    store = store or DataStore()
    await store.initialize()

    # The day's real XGBoost call — echoed onto the row so the track record's
    # "XGBoost baseline" is the actual model, not this engine's own neutrality.
    # None when today's LLM chain has not run (or had no prediction): the row
    # then stores NULL, which the evaluator excludes from that baseline.
    ml_prediction_result, ml_source = await _load_todays_ml_prediction(
        args.symbol, date.today(), store=store
    )

    use_mapper = not args.no_llm
    context = None
    if use_mapper:
        context, closes, source_name = await _build_engine_map_context(
            args, provider_order, store=store, prediction=ml_prediction_result
        )
    elif args.source == "db":
        prices, source_name = await _load_prices_from_db(
            args.symbol, args.window, store=store
        )
        closes = [p.close for p in prices]
    else:
        closes, source_name = await _load_closes_from_provider(
            args.symbol, args.window, provider_order
        )

    if not closes:
        print(f"No closes available for {args.symbol} from {source_name} — cannot forecast.")
        return

    # ── θ selection ──────────────────────────────────────────────────────────
    calibration_run_id: str | None = None
    if args.params_file:
        try:
            base_theta = EngineParams.model_validate_json(
                Path(args.params_file).read_text(encoding="utf-8")
            )
        except (OSError, ValueError) as exc:
            print(f"Cannot load theta from {args.params_file}: {exc}")
            return
        theta_source = f"params-file:{args.params_file}"
    else:
        calibration = await store.fetch_latest_met_calibration(args.symbol)
        if calibration is not None:
            try:
                base_theta = EngineParams.model_validate(calibration.best_params)
                calibration_run_id = str(calibration.run_id)
                theta_source = f"calibration_run:{calibration.run_id}"
            except ValueError as exc:
                print(f"  Stored calibrated theta invalid ({exc!r}) — using default theta.")
                base_theta = EngineParams()
                theta_source = "default-theta"
        else:
            base_theta = EngineParams()
            theta_source = "default-theta"

    result = await run_engine_forecast(
        symbol=args.symbol,
        forecast_date=date.today(),
        closes=closes,
        base_theta=base_theta,
        theta_source=theta_source,
        calibration_run_id=calibration_run_id,
        context=context,
        use_mapper=use_mapper,
        replications=args.replications,
        steps=args.steps,
        source=source_name,
        ml_prediction=(
            ml_prediction_result.predicted_direction.value
            if ml_prediction_result is not None
            else None
        ),
        ml_confidence=(
            ml_prediction_result.confidence
            if ml_prediction_result is not None
            else None
        ),
        ml_source=ml_source,
    )

    _sep()
    print("  ENGINE FORECAST — daily numeric verdict (plan 010)")
    _sep()
    print(f"  Symbol           : {args.symbol}  ({source_name}, {len(closes)} closes, "
          f"latest {result.latest_price:,.2f})")
    print(f"  Theta            : {theta_source}")
    if result.ml_prediction is None:
        print("  XGBoost echo     : NULL — no same-day LLM-chain run to read it "
              "from (excluded from the evaluator's XGBoost baseline)")
    else:
        print(f"  XGBoost echo     : {result.ml_prediction} "
              f"({result.ml_confidence:.2f}) from {result.ml_source}")
    print(f"  Engine           : {result.replications} replications x "
          f"{result.steps} steps  (seed base {result.seed_base}; 1 step ~ 1 day)")
    if result.signals is not None:
        print(f"  Signals          : excitement {result.signals.crowd_excitement:+.2f}  "
              f"bias {result.signals.directional_bias:+.2f}  "
              f"shock {result.signals.news_shock:.2f}  "
              f"uncertainty {result.signals.uncertainty:.2f}"
              f"{'  (FALLBACK - mapper failed)' if result.mapper_fallback else ''}")
    _sep("-")
    print(f"  {'Horizon':<12}{'verdict':>10}{'conf':>8}{'p_up':>8}{'p_down':>8}"
          f"{'p_neut':>8}{'mean%':>9}")
    for label, fc in (("short (1d)", result.short), ("medium (7d)", result.medium)):
        print(f"  {label:<12}{fc.direction:>10}{fc.confidence:>8.2f}{fc.p_up:>8.2f}"
              f"{fc.p_down:>8.2f}{fc.p_neutral:>8.2f}{fc.mean_return_pct:>9.2f}")
    print(f"  Agreement fractions over N={result.replications} seeded replications "
          f"(threshold +/-{result.short.threshold_pct:.1f}%).")
    print(f"  State mix (1d)   : buy {result.short.buy_fraction:.2f}  "
          f"sell {result.short.sell_fraction:.2f}  hold {result.short.hold_fraction:.2f}  "
          f"dominant {result.short.dominant_state}")
    _sep("-")

    if args.no_persist:
        print("  Not persisted (--no-persist).")
    else:
        record = await persist_engine_forecast(result, store)
        if record is not None:
            rows = await store.fetch_simulations(args.symbol, date.today(), date.today())
            landed = any(r.run_id == record.run_id for r in rows)
            print(f"  Stored run_id    : {record.run_id}  "
                  f"(engine {ENGINE_FORECAST_VERSION}"
                  f"{', verified' if landed else ', NOT FOUND on re-read'})")
        else:
            print("  NOT STORED — persistence failed (see logs).")

    _sep()
    print(f"  LLM calls this run: {result.llm_calls}. "
          f"For informational purposes only. Not financial advice.")
    _sep()

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(result.model_dump(mode="json"), handle,
                      ensure_ascii=False, indent=2, default=str)
        print(f"  JSON written to {args.json_out}")


def _fmt_rate(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


async def handle_evaluate_command(args: argparse.Namespace) -> None:
    """Track record of stored simulation runs. Reads the DB only — zero cost."""
    from datetime import timedelta

    from ai.ml.track_record import evaluate_track_record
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
        engine_version=args.engine,
        all_engines=args.all_engines,
        bias_field=args.bias,
    )

    _sep()
    print("  TRACK RECORD")
    _sep()
    print(f"  Symbol           : {report.symbol}")
    print(f"  Bias scored      : {report.bias_field}-term")
    print(f"  Horizon          : {report.horizon_days}d   "
          f"Threshold: +/-{report.threshold_pct:.2f}%")
    print(f"  Engine(s) scored : {', '.join(report.engine_versions) or 'n/a'}")
    print(f"  Run policy       : {'all runs' if args.all_runs else 'latest run per day'}")
    _sep("-")
    print(f"  Runs available   : {report.n_runs_available}")
    print(f"  Excluded (engine): {report.n_runs_excluded_by_engine}")
    print(f"  Superseded       : {report.n_runs_superseded}")
    print(f"  Not yet scoreable: {report.n_skipped_no_realized_price}  (no realized close)")
    print(f"  Evaluated days   : {report.n_evaluated}")
    _sep("-")
    print(f"  Hit rate             : {_fmt_rate(report.hit_rate)}"
          f"   ({report.n_evaluated} days)")
    print(f"  Directional hit rate : {_fmt_rate(report.directional_hit_rate)}"
          f"   ({report.n_directional} days, realized-NEUTRAL excluded)")
    _sep("-")
    print("  Baselines (same evaluated days)")
    print(f"    XGBoost        : {_fmt_rate(report.baselines.xgboost)}"
          f"   ({report.baselines.xgboost_n} days)")
    if report.baselines.xgboost_n < report.n_evaluated:
        print(f"                     {report.n_evaluated - report.baselines.xgboost_n} "
              f"day(s) excluded — the run stored no XGBoost prediction "
              f"(the numeric engine trains no model)")
    print(f"    Always UP      : {_fmt_rate(report.baselines.always_up)}"
          f"   ({report.n_evaluated} days)")
    print(f"    Persistence    : {_fmt_rate(report.baselines.persistence)}"
          f"   ({report.baselines.persistence_n} days)")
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
    if args.all_engines and len(report.engine_versions) > 1:
        print("  WARNING: --all-engines mixes incomparable runs. Prompt and aggregation")
        print("  changes between engine versions make these hit rates non-equivalent.")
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

    from ai.ml.weekly_digest import build_weekly_digest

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
        engine_version=args.engine,
        threshold_pct=args.threshold,
    )

    from ai.chains.weekly_report_chain import weekly_review_facts
    from ai.ml.track_record import evaluate_track_record

    cumulative = None
    if digest.engine_version:
        try:
            cumulative = evaluate_track_record(
                simulations, prices, engine_version=digest.engine_version
            )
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
    print(f"  Engine         : {digest.engine_version or 'n/a'}")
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

    $0 of engine/simulation work — reads simulation_runs, calibration_runs,
    prices and sentiments, then spends exactly one narrative LLM call (plus one
    translation call for tr/de; a failed translation ships English honestly).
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


async def main_async(argv: Sequence[str] | None = None):
    import os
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
    if args.command == "engine-realism":
        return await handle_engine_realism_command(args)
    if args.command == "engine-map":
        return await handle_engine_map_command(args)
    if args.command == "engine-calibrate":
        return await handle_engine_calibrate_command(args)
    if args.command == "engine-forecast":
        return await handle_engine_forecast_command(args)
    if args.command == "customer-report":
        return await handle_customer_report_command(args)
    return await handle_analysis_command(args)


if __name__ == "__main__":
    asyncio.run(main_async())
