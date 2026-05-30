"""LLM service for game-theoretic market structure evaluation."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import LLMModelServiceConfig
from ai.schemas.simulation.game_theory import GameTheoryEvaluation, TrapType
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.simulation.game_theory")


class GameTheoryService:
    """Performs game-theoretic analysis of market structure.

    execute(prompt) expects json.dumps({
        "context": SimulationContext dict,
        "population_summary": str,
        "market_maker_summary": str
    }, ensure_ascii=False).
    Returns GameTheoryEvaluation.
    """

    def __init__(self, config: LLMModelServiceConfig) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="game_theory_service",
        tags=["game_theory"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> GameTheoryEvaluation:
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "GameTheoryService"})
            parsed = json.loads(raw)
            if "disclaimer" not in parsed or not parsed["disclaimer"]:
                parsed["disclaimer"] = GameTheoryEvaluation.__fields__["disclaimer"].default
            if "trap_type" in parsed:
                parsed["trap_type"] = TrapType(parsed["trap_type"])
            return GameTheoryEvaluation(**parsed)
        except Exception as exc:
            raise ExternalAPIError(f"GameTheoryService failed: {exc}") from exc
