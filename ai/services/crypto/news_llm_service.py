"""AI service for fetching daily crypto news via Perplexity."""
from __future__ import annotations

from datetime import date

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.prompts.crypto.news_prompt import build_news_user_prompt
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

    async def fetch_for_date(self, target_date: date, asset: str) -> str:
        """Return a news summary string for *asset* on *target_date*."""
        user_prompt = build_news_user_prompt(target_date.isoformat(), asset)
        try:
            logger.info({"message": "llm_call news", "date": str(target_date), "asset": asset})
            return await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=user_prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
            )
        except Exception as exc:
            raise ExternalAPIError(f"News LLM call failed for {target_date}: {exc}") from exc
