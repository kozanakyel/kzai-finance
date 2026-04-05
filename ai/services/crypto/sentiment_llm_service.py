"""AI service for analyzing sentiment from daily crypto news text."""

from __future__ import annotations

import json

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.schemas.crypto.sentiment_response import SentimentResponse
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.crypto.sentiment")


class SentimentLLMService:
    """Analyzes crypto market sentiment from news text (default: OpenAI JSON mode)."""

    def __init__(
        self,
        config: LLMModelServiceConfig = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG,
    ) -> None:
        self.config = config

    async def execute(self, prompt: str) -> SentimentResponse:
        """Return a structured :class:`SentimentResponse`.

        Args:
            prompt: ``json.dumps({"news_text": str}, ensure_ascii=False)``
        """
        try:
            logger.info({"message": "llm_call sentiment", "prompt_len": len(prompt)})
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            parsed = json.loads(raw)
            return SentimentResponse(**parsed)
        except Exception as exc:
            raise ExternalAPIError(f"Sentiment LLM call failed: {exc}") from exc
