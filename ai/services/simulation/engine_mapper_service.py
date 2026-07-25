"""LLM service that reads market context into engine-parameter signals (plan 007)."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import LLMModelServiceConfig
from ai.schemas.simulation.engine_mapping import EngineParameterSignals
from core.exceptions.errors import ExternalAPIError
from infra.libs.logger import get_logger

logger = get_logger("ai.services.simulation.engine_mapper")


class EngineParameterMapperService:
    """The one daily LLM call behind the numeric engine (plan 007).

    execute(prompt) expects json.dumps(SimulationContext dict, ensure_ascii=False)
    wrapped by build_engine_mapper_prompt. Returns EngineParameterSignals.

    Missing signal fields default to neutral (a partial reply degrades
    gracefully); out-of-range values fail pydantic validation and surface as
    ExternalAPIError — the agent's fallback handles them, nothing is silently
    clipped here.
    """

    def __init__(self, config: LLMModelServiceConfig) -> None:
        self.config = config

    @traceable(
        run_type="llm",
        name="engine_mapper_service",
        tags=["engine_mapper"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> EngineParameterSignals:
        try:
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
            )
            logger.info({
                "message": "execute_done",
                "response": raw[:500],
                "ai_service": "EngineParameterMapperService",
            })
            return EngineParameterSignals.model_validate(json.loads(raw))
        except Exception as exc:
            raise ExternalAPIError(f"EngineParameterMapperService failed: {exc}") from exc
