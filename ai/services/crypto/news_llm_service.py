"""AI service for fetching daily crypto news via Perplexity."""

from __future__ import annotations

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.crypto.news")


class NewsLLMService:
    """Fetches daily market-impact news summaries from an LLM (default: Perplexity)."""

    def __init__(
        self,
        config: LLMModelServiceConfig = AI_SETTINGS.NEWS_SERVICE_CONFIG,
    ) -> None:
        self.config = config

    async def execute(self, prompt: str) -> str:
        """Return a news summary string.

        Args:
            prompt: ``json.dumps({"target_date": "YYYY-MM-DD", "asset": str}, ensure_ascii=False)``
        """
        try:
            logger.info({"message": "llm_call news", "prompt_len": len(prompt)})
            return await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
            )
        except Exception as exc:
            raise ExternalAPIError(f"News LLM call failed: {exc}") from exc
