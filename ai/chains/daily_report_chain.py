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
) -> DailyFinancialReport:
    """Run analysis first, then produce a report from the assembled snapshot."""
    logger.info(
        {
            "message": "daily_report_chain_start",
            "symbol": request.symbol,
            "report_date": str(request.report_date),
            "lookback_days": request.lookback_days,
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
    logger.info(
        {
            "message": "daily_report_chain_done",
            "symbol": request.symbol,
            "markdown": str(report.markdown_path) if report.markdown_path else None,
            "pdf": str(report.pdf_path) if report.pdf_path else None,
        }
    )
    return report
