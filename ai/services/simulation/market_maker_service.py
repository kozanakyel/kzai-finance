"""LLM service for simulated market maker incentive analysis."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import LLMModelServiceConfig
from ai.schemas.simulation.market_maker import MarketMakerDecision
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.simulation.market_maker")


class MarketMakerService:
    """Models simulated market maker incentives based on population behavior.

    execute(prompt) expects json.dumps({
        "context": SimulationContext dict,
        "population_summary": str
    }, ensure_ascii=False).
    Returns MarketMakerDecision.
    """

    def __init__(self, config: LLMModelServiceConfig) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="market_maker_service",
        tags=["market_maker"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> MarketMakerDecision:
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "MarketMakerService"})
            parsed = json.loads(raw)
            if "disclaimer" not in parsed or not parsed["disclaimer"]:
                parsed["disclaimer"] = MarketMakerDecision.__fields__["disclaimer"].default
            return MarketMakerDecision(**parsed)
        except Exception as exc:
            raise ExternalAPIError(f"MarketMakerService failed: {exc}") from exc
