"""Agent that generates probability-weighted market scenarios."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.prompts.simulation.scenario_prompt import build_scenario_prompt
from ai.schemas.simulation.scenario import FutureScenario, OracleScenarioSet, ScenarioType
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.services.simulation.scenario_generator_service import ScenarioGeneratorService
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.simulation.scenario_generator")

_DEFAULT_SCENARIOS = [
    FutureScenario(
        scenario_type=ScenarioType.BULL, probability=0.30,
        price_target_pct=10.0, key_catalyst="Positive momentum continues",
        narrative="Market sustains current trajectory with continued buying pressure.",
        invalidation_condition="Price breaks below recent support",
    ),
    FutureScenario(
        scenario_type=ScenarioType.BASE, probability=0.50,
        price_target_pct=2.0, key_catalyst="Consolidation phase",
        narrative="Market consolidates without major catalyst in either direction.",
        invalidation_condition="Volume surge above 2x 30-day average",
    ),
    FutureScenario(
        scenario_type=ScenarioType.BEAR, probability=0.20,
        price_target_pct=-10.0, key_catalyst="Negative macro shock",
        narrative="Risk-off sentiment triggers broad market decline.",
        invalidation_condition="Institutional buying absorbs selling pressure",
    ),
]


class ScenarioGeneratorAgent:
    """Generates 3-5 alternative future scenarios from current market context.

    Runs first in the simulation chain so its output can be passed to
    personality agents and strategic agents.
    """

    def __init__(self, config: LLMModelServiceConfig | None = None) -> None:
        self._config = config or AI_SETTINGS.SCENARIO_GENERATOR_CONFIG
        self._service = ScenarioGeneratorService(self._config)

    @traceable(
        run_type="chain",
        name="scenario_generator_agent",
        tags=["scenario_generator_agent"],
        metadata={"version": "1.0"},
    )
    async def run(self, context: SimulationContext) -> OracleScenarioSet:
        try:
            prompt = build_scenario_prompt(
                json.dumps(context.model_dump(mode="json"), ensure_ascii=False)
            )
            result = await self._service.execute(prompt)
            logger.info(
                {
                    "message": "run_done",
                    "response": f"dominant={result.dominant_scenario} scenarios={len(result.scenarios)} confidence={result.overall_confidence:.2f}",
                    "ai_service": "ScenarioGeneratorAgent",
                }
            )
            return result
        except Exception as exc:
            logger.warning("scenario_generator_failed: %r — using defaults", exc)
            return OracleScenarioSet(
                scenarios=_DEFAULT_SCENARIOS,
                dominant_scenario=ScenarioType.BASE,
                overall_confidence=0.3,
            )
