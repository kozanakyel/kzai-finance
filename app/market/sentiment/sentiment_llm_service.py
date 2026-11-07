"""AI service for analyzing sentiment from daily crypto news text."""

from __future__ import annotations

from app.market.sentiment.sentiment_response import SentimentResponse
from app.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from app.shared.errors import ExternalAPIError
from app.infra.llm.json_text import parse_json_object
from app.shared.logger import get_logger
from app.infra.services.tracing import report_llm_usage, traceable

logger = get_logger("ai.market.news.sentiment")


class SentimentLLMService:
    """Analyzes crypto market sentiment from news text (default: OpenAI JSON mode)."""

    def __init__(
        self,
        config: LLMModelServiceConfig = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG,
    ) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="sentiment_llm_service",
        tags=["sentiment_llm"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> SentimentResponse:
        """Return a structured :class:`SentimentResponse`.

        Args:
            prompt: ``build_newspaper_sentiment_prompt(asset, symbol, news_text)``, i.e.
                ``json.dumps({"asset": str, "symbol": str, "news_text": str}, ensure_ascii=False)``
        """
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
                **({"reasoning_effort": self.config.reasoning_effort} if self.config.reasoning_effort else {}),
            )
            report_llm_usage(self.config.service, self.config.model)
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "SentimentLLMService"})
            parsed = parse_json_object(raw)
            return SentimentResponse(**parsed)
        except Exception as exc:
            raise ExternalAPIError(f"Sentiment LLM call failed: {exc}") from exc
