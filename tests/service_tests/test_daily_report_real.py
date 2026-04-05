from __future__ import annotations

import json
import os
from datetime import date

import pytest
from openai import BadRequestError, NotFoundError, PermissionDeniedError

from ai.agents.report_agent import ReportAgent
from ai.chains.crypto_analysis_chain import run_crypto_analysis_chain
from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.prompts.crypto.report_writer_prompt import build_report_writer_prompt
from ai.services.reporting.report_research_service import ReportResearchService
from ai.services.reporting.report_writer_llm_service import ReportWriterLLMService
from core.config.settings import settings
from core.domain.reporting import DailyReportRequest
from main import handle_report_command, parse_args


def _require_secret(env_name: str, settings_value: str) -> None:
    if os.getenv(env_name, "").strip():
        return
    if settings_value.strip():
        return
    pytest.skip(f"{env_name} is required for real-data report tests.")


async def _run_or_skip_model_access(coro):
    try:
        return await coro
    except (BadRequestError, NotFoundError, PermissionDeniedError) as exc:
        message = str(exc).lower()
        if "model" in message and ("not found" in message or "access" in message):
            pytest.skip(f"Model is not available for this API key: {exc}")
        raise


@pytest.mark.asyncio
async def test_report_agent_builds_snapshot_from_real_chain(
    real_store,
    integration_end_date: date,
):
    result = await run_crypto_analysis_chain(
        symbol="BTCUSDT",
        days=4,
        end_date=integration_end_date,
        store=real_store,
    )
    request = DailyReportRequest(
        symbol="BTCUSDT",
        report_date=integration_end_date,
        lookback_days=4,
        formats=["md"],
    )

    snapshot = ReportAgent.build_market_snapshot(request, result)

    assert snapshot.latest_price is not None
    assert snapshot.latest_sentiment is not None
    assert snapshot.prediction is not None
    assert snapshot.latest_price.date == integration_end_date
    assert snapshot.asset == "BTC"


@pytest.mark.asyncio
async def test_report_research_service_collects_real_evidence(
    integration_end_date: date,
):
    _require_secret("OPENAI_API_KEY", settings.openai_api_key)

    service = ReportResearchService(max_sources=3)
    prompt = json.dumps(
        {
            "symbol": "BTCUSDT",
            "asset": "BTC",
            "report_date": integration_end_date.isoformat(),
        },
        ensure_ascii=False,
    )
    bundle = await service.execute(prompt=prompt)

    assert bundle.query
    assert bundle.summary or bundle.items or bundle.warnings
    if bundle.items:
        assert len(bundle.items) > 0


@pytest.mark.asyncio
async def test_report_writer_service_generates_real_sections(
    real_store,
    real_llm_agents,
    integration_end_date: date,
):
    _require_secret("OPENAI_API_KEY", settings.openai_api_key)
    _require_secret("PERPLEXITY_API_KEY", settings.perplexity_api_key)

    result = await run_crypto_analysis_chain(
        symbol="BTCUSDT",
        days=4,
        end_date=integration_end_date,
        store=real_store,
    )
    request = DailyReportRequest(
        symbol="BTCUSDT",
        report_date=integration_end_date,
        lookback_days=4,
        formats=["md"],
    )
    snapshot = ReportAgent.build_market_snapshot(request, result)
    research_prompt = json.dumps(
        {
            "symbol": "BTCUSDT",
            "asset": "BTC",
            "report_date": integration_end_date.isoformat(),
            "latest_close": (
                snapshot.latest_price.close if snapshot.latest_price else None
            ),
        },
        ensure_ascii=False,
    )
    evidence = await ReportResearchService(max_sources=3).execute(
        prompt=research_prompt
    )

    live_openai = real_llm_agents["openai_service"]
    cfg = AI_SETTINGS.REPORT_WRITER_CONFIG
    writer = ReportWriterLLMService(
        config=LLMModelServiceConfig(
            service=live_openai,
            system_prompt=cfg.system_prompt,
            model=cfg.model,
            max_tokens=cfg.max_tokens,
            response_format=cfg.response_format,
        )
    )
    response = await _run_or_skip_model_access(
        writer.execute(prompt=build_report_writer_prompt(snapshot, evidence))
    )

    assert response.executive_summary
    assert response.market_overview
    assert response.sentiment_summary
    assert response.prediction_outlook
    assert response.feature_drivers


@pytest.mark.asyncio
async def test_report_command_generates_real_artifacts(
    real_store,
    integration_end_date: date,
    tmp_path,
):
    _require_secret("OPENAI_API_KEY", settings.openai_api_key)
    _require_secret("PERPLEXITY_API_KEY", settings.perplexity_api_key)

    args = parse_args(
        [
            "report",
            "--date",
            integration_end_date.isoformat(),
            "--lookback-days",
            "4",
            "--output-dir",
            str(tmp_path),
            "--formats",
            "md,pdf",
            "--max-sources",
            "3",
        ]
    )
    report = await handle_report_command(args, store=real_store)

    assert report.markdown_path is not None and report.markdown_path.exists()
    assert report.pdf_path is not None and report.pdf_path.exists()
    assert report.manifest_path is not None and report.manifest_path.exists()
    assert report.markdown_path.read_text(encoding="utf-8").startswith(
        "# BTCUSDT Daily Financial Report"
    )
    assert report.pdf_path.stat().st_size > 0
