"""LLM service for getting a financial personality agent decision."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import LLMModelServiceConfig
from ai.schemas.simulation.personality import FinancialPersonalityType, MarketAction, PersonalityDecision
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.simulation.personality")


class PersonalityDecisionService:
    """Calls an LLM to get a trading decision from a specific financial personality.

    execute(prompt) expects:
        json.dumps({
            "symbol": str,
            "asset": str,
            "simulation_date": str,
            "latest_price": float,
            "price_change_24h_pct": float,
            "overall_sentiment": float,
            "news_headlines": list[str],
            "ml_prediction": str,
            "ml_confidence": float,
            ...
        }, ensure_ascii=False)

    Returns PersonalityDecision with personality_type already set.
    """

    def __init__(
        self,
        config: LLMModelServiceConfig,
        personality_type: FinancialPersonalityType,
    ) -> None:
        self.config = config
        self.personality_type = personality_type

    @traceable(
        run_type="llm",
        name="personality_decision_service",
        tags=["personality_decision"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> PersonalityDecision:
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "PersonalityDecisionService"})
            parsed = json.loads(raw)
            parsed["personality_type"] = self.personality_type.value
            return PersonalityDecision(**parsed)
        except Exception as exc:
            raise ExternalAPIError(
                f"PersonalityDecisionService [{self.personality_type}] failed: {exc}"
            ) from exc
