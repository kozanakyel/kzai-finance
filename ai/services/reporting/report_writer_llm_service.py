"""LLM-backed writer for structured daily financial reports."""

from __future__ import annotations

from langsmith import traceable

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.schemas.reporting.daily_report_response import DailyReportResponse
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

    @traceable(
        run_type="llm",
        name="report_writer_llm_service",
        tags=["report_writer"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> DailyReportResponse:
        """Generate a structured daily report from a JSON prompt.

        Args:
            prompt: ``json.dumps({"symbol": str, "snapshot": dict, "evidence": list}, ensure_ascii=False)``
        """
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "ReportWriterLLMService"})
            return DailyReportResponse.model_validate_json(raw)
        except Exception as exc:
            raise ExternalAPIError(f"Report writer LLM call failed: {exc}") from exc
