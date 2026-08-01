"""Chain for generating filesystem daily financial report artifacts."""
from __future__ import annotations

from ai.agents.report_agent import ReportAgent
from ai.chains.crypto_analysis_chain import run_crypto_analysis_chain
from core.domain.reporting import DailyFinancialReport, DailyReportRequest
from core.domain.repositories import IDataStore
from infra.libs.logger import get_logger

logger = get_logger("ai.chains.daily_report")


async def run_daily_report_chain(
    request: DailyReportRequest,
    store: IDataStore,
    report_agent: ReportAgent | None = None,
    analysis_runner=run_crypto_analysis_chain,
    simulate: bool = False,
) -> DailyFinancialReport:
    """Run analysis first, then produce a report from the assembled snapshot.

    Args:
        request: Report parameters (symbol, date, lookback, formats, etc.)
        store: Database store for caching price/news/sentiment data.
        report_agent: Optional pre-constructed ReportAgent (for testing).
        analysis_runner: Optional analysis chain runner (for testing).
        simulate: If True, also runs FinancialSimulationChain and attaches
                  SimulationResult to DailyFinancialReport.simulation_result.
    """
    logger.info(
        {
            "message": "daily_report_chain_start",
            "symbol": request.symbol,
            "report_date": str(request.report_date),
            "lookback_days": request.lookback_days,
            "simulate": simulate,
        }
    )
    analysis_result = await analysis_runner(
        symbol=request.symbol,
        days=request.lookback_days,
        end_date=request.report_date,
        store=store,
    )
    agent = report_agent or ReportAgent()
    report = await agent.create_report(request, analysis_result)

    if simulate:
        try:
            from ai.chains.daily_newspaper_chain import (
                digest_or_none,
                get_or_create_daily_newspaper,
            )
            from ai.chains.financial_simulation_chain import (
                FinancialSimulationChain,
                persist_simulation_result,
            )
            from ai.agents.report_agent import ReportAgent as _RA
            snapshot = _RA.build_market_snapshot(request, analysis_result)
            # Read-only: a report re-run must never silently spend search money.
            # The daily cron / `simulation` CLI are the paths that create papers.
            paper = await get_or_create_daily_newspaper(
                request.symbol, request.report_date, store, create_if_missing=False
            )
            sim_chain = FinancialSimulationChain()
            sim_result = await sim_chain.run(snapshot, newspaper_digest=digest_or_none(paper))
            # Append to the run log. Never raises; returns None on a failed write, so
            # a database problem cannot cost us the report we already generated.
            record = await persist_simulation_result(sim_result, store)
            if record is None:
                report.warnings.append("Simulation result was not persisted")
            report = report.model_copy(update={"simulation_result": sim_result})
            logger.info(
                {
                    "message": "simulation_attached",
                    "symbol": request.symbol,
                    "short_term_bias": sim_result.final_short_term_bias,
                    "confidence": sim_result.final_confidence,
                    "run_id": str(record.run_id) if record else None,
                }
            )
        except Exception as exc:
            logger.warning("simulation_chain_failed: %r — report continues without simulation", exc)
            report.warnings.append(f"Simulation failed: {exc!r}")

    logger.info(
        {
            "message": "daily_report_chain_done",
            "symbol": request.symbol,
            "markdown": str(report.markdown_path) if report.markdown_path else None,
            "pdf": str(report.pdf_path) if report.pdf_path else None,
            "simulation": report.simulation_result is not None,
        }
    )
    return report
