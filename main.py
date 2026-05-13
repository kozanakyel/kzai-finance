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
from ai.services.reporting.report_translation_service import ReportTranslationService
from core.config.settings import settings
from core.domain.reporting import DailyReportRequest
from infra.db.store import DataStore
from infra.reporting.markdown_renderer import MarkdownRenderer
from infra.reporting.pdf_renderer import PdfRenderer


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

    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    args_list = list(argv) if argv is not None else None
    if args_list is None:
        import sys

        args_list = sys.argv[1:]
    if not args_list or args_list[0] not in {"analysis", "report", "simulation"}:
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
    from ai.chains.financial_simulation_chain import FinancialSimulationChain
    from core.domain.reporting import DailyReportRequest

    request = DailyReportRequest(
        symbol=args.symbol,
        report_date=args.date,
        lookback_days=args.lookback_days,
    )
    snapshot = _RA.build_market_snapshot(request, result_dict)
    sim_chain = FinancialSimulationChain()
    sim = await sim_chain.run(snapshot)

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
    return await handle_analysis_command(args)


if __name__ == "__main__":
    asyncio.run(main_async())
