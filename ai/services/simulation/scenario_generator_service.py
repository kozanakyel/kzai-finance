"""LLM service for generating alternative future market scenarios."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import LLMModelServiceConfig
from ai.schemas.simulation.scenario import OracleScenarioSet, ScenarioType, FutureScenario
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.simulation.scenario")


class ScenarioGeneratorService:
    """Generates probability-weighted market scenarios from current conditions.

    execute(prompt) expects json.dumps(SimulationContext dict, ensure_ascii=False).
    Returns OracleScenarioSet.
    """

    def __init__(self, config: LLMModelServiceConfig) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="scenario_generator_service",
        tags=["scenario_generator"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> OracleScenarioSet:
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "ScenarioGeneratorService"})
            parsed = json.loads(raw)
            scenarios = [FutureScenario(**s) for s in parsed.get("scenarios", [])]
            dominant = ScenarioType(parsed.get("dominant_scenario", ScenarioType.BASE.value))
            confidence = float(parsed.get("overall_confidence", 0.5))
            return OracleScenarioSet(
                scenarios=scenarios,
                dominant_scenario=dominant,
                overall_confidence=confidence,
            )
        except Exception as exc:
            raise ExternalAPIError(f"ScenarioGeneratorService failed: {exc}") from exc
