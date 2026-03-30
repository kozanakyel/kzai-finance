"""AI service for generating search queries via LLM (JSON mode)."""

from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.prompts.crypto.newspaper_query_prompt import build_newspaper_query_prompt
from ai.schemas.crypto.newspaper_response import NewspaperQueries
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.crypto.newspaper_query")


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
    async def generate_queries(
        self, asset: str, symbol: str, report_date: str
    ) -> NewspaperQueries:
        """Call LLM with JSON mode to produce 6 search queries."""
        user_prompt = build_newspaper_query_prompt(asset, symbol, report_date)
        try:
            logger.info(
                {
                    "message": "generating_newspaper_queries",
                    "asset": asset,
                    "symbol": symbol,
                    "report_date": report_date,
                }
            )
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=user_prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            data = json.loads(raw)
            return NewspaperQueries(**data)
        except Exception as exc:
            raise ExternalAPIError(
                f"Newspaper query generation failed for {symbol}: {exc}"
            ) from exc
