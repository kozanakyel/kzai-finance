"""Agent that maps today's market context onto the numeric engine's θ (plan 007).

One cheap LLM call per day, never per-step decisions. Any failure — refused
call, malformed JSON, out-of-range signal — degrades to the plan 006
realism-tuned default θ (``fallback=True``): a bad day for the LLM is just a
default-θ day, never a novel θ.
"""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.engine.parameter_mapping import signals_to_params
from ai.engine.parameters import EngineParams
from ai.prompts.simulation.engine_mapper_prompt import build_engine_mapper_prompt
from ai.schemas.simulation.engine_mapping import (
    EngineParameterSignals,
    MappedEngineParams,
)
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.services.simulation.engine_mapper_service import EngineParameterMapperService
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.simulation.engine_mapper")


class EngineParameterMapperAgent:
    """SimulationContext → MappedEngineParams (signals + tilted θ)."""

    def __init__(self, config: LLMModelServiceConfig | None = None) -> None:
        self._config = config or AI_SETTINGS.ENGINE_MAPPER_CONFIG
        self._service = EngineParameterMapperService(self._config)

    @traceable(
        run_type="chain",
        name="engine_mapper_agent",
        tags=["engine_mapper_agent"],
        metadata={"version": "1.0"},
    )
    async def run(
        self,
        context: SimulationContext,
        base: EngineParams | None = None,
    ) -> MappedEngineParams:
        """Map context onto θ, tilting from `base` (default θ when None).

        Passing a calibrated θ as `base` lets the daily signals ride on top of
        the GA winner instead of the hand-tuned default (plan 010). The fallback
        degrades to that same base, so a bad LLM day never discards calibration.
        """
        try:
            prompt = build_engine_mapper_prompt(
                json.dumps(context.model_dump(mode="json"), ensure_ascii=False)
            )
            signals = await self._service.execute(prompt)
            params = signals_to_params(signals, base=base)
            logger.info({
                "message": "run_done",
                "response": (
                    f"excitement={signals.crowd_excitement:+.2f} "
                    f"bias={signals.directional_bias:+.2f} "
                    f"shock={signals.news_shock:.2f} "
                    f"uncertainty={signals.uncertainty:.2f}"
                ),
                "ai_service": "EngineParameterMapperAgent",
            })
            return MappedEngineParams(params=params, signals=signals, fallback=False)
        except Exception as exc:
            logger.warning("engine_mapper_failed: %r — falling back to base theta", exc)
            return MappedEngineParams(
                params=base or EngineParams(),
                signals=EngineParameterSignals(rationale=f"mapper failed: {exc!r}"),
                fallback=True,
            )
