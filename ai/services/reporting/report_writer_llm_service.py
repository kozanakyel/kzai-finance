"""LLM-backed writer for structured daily financial reports."""
from __future__ import annotations

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.prompts.crypto.report_writer_prompt import build_report_writer_prompt
from ai.schemas.reporting.daily_report_response import DailyReportResponse
from core.domain.reporting import EvidenceBundle, MarketSnapshot
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.reporting.writer")


class ReportWriterLLMService:
    """Generate structured daily report sections as strict JSON."""

    def __init__(
        self,
        config: LLMModelServiceConfig = AI_SETTINGS.REPORT_WRITER_CONFIG,
    ) -> None:
        self.config = config

    async def generate(self, snapshot: MarketSnapshot, evidence: EvidenceBundle) -> DailyReportResponse:
        prompt = build_report_writer_prompt(snapshot, evidence)
        try:
            logger.info(
                {
                    "message": "llm_call report_writer",
                    "symbol": snapshot.symbol,
                    "report_date": str(snapshot.report_date),
                    "evidence_count": len(evidence.items),
                }
            )
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            return DailyReportResponse.model_validate_json(raw)
        except Exception as exc:
            raise ExternalAPIError(f"Report writer LLM call failed: {exc}") from exc
