"""AI service for generating search queries via LLM (JSON mode)."""

from __future__ import annotations

from app.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from app.infra.llm.json_text import parse_json_object
from app.infra.services.tracing import report_llm_usage, traceable
from app.market.newspaper.newspaper_response import NewspaperQueries
from app.shared.errors import ExternalAPIError
from app.shared.logger import get_logger

logger = get_logger("ai.market.news.newspaper_query")


class NewspaperQueryService:
    """Generates exactly 6 search queries for the NewspaperAgent via LLM."""

    def __init__(
        self,
        config: LLMModelServiceConfig = AI_SETTINGS.NEWSPAPER_QUERY_CONFIG,
    ) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="newspaper_query_generation",
        tags=["newspaper_query_generation"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> NewspaperQueries:
        """Call LLM with JSON mode to produce 6 search queries.

        Args:
            prompt: ``json.dumps({"asset": str, "symbol": str, "report_date": str}, ensure_ascii=False)``
        """
        try:
            logger.info(
                {
                    "message": "generating_newspaper_queries",
                    "prompt_len": len(prompt),
                }
            )
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
                **({"reasoning_effort": self.config.reasoning_effort} if self.config.reasoning_effort else {}),
            )
            report_llm_usage(self.config.service, self.config.model)
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "NewspaperQueryService"})
            data = parse_json_object(raw)
            return NewspaperQueries(**data)
        except Exception as exc:
            raise ExternalAPIError(f"Newspaper query generation failed: {exc}") from exc
