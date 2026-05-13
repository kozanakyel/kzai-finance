"""Agent that evaluates the market as a strategic game."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.prompts.simulation.game_theory_prompt import build_game_theory_prompt
from ai.schemas.simulation.game_theory import GameTheoryEvaluation, TrapType
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.services.simulation.game_theory_service import GameTheoryService
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.simulation.game_theorist")

_FALLBACK = GameTheoryEvaluation(
    trap_type=TrapType.NONE,
    trap_probability=0.0,
    dominant_group="Unknown",
    payoff_summary="Game theory analysis unavailable.",
    strategic_interpretation="Insufficient data for game theory evaluation.",
    short_term_bias="neutral",
    medium_term_risk="medium",
)


class GameTheoristAgent:
    """Evaluates market structure as a strategic game between participant groups."""

    def __init__(self, config: LLMModelServiceConfig | None = None) -> None:
        self._config = config or AI_SETTINGS.GAME_THEORY_CONFIG
        self._service = GameTheoryService(self._config)

    @traceable(
        run_type="chain",
        name="game_theorist_agent",
        tags=["game_theorist_agent"],
        metadata={"version": "1.0"},
    )
    async def run(
        self,
        context: SimulationContext,
        market_pressure: MarketPressureResult,
        market_maker: MarketMakerDecision,
    ) -> GameTheoryEvaluation:
        try:
            population_summary = (
                f"Net bias: {market_pressure.net_market_bias} "
                f"(strength={market_pressure.bias_strength:.2f}), "
                f"Buy pressure: {market_pressure.total_buy_pressure:.1%}, "
                f"Sell pressure: {market_pressure.total_sell_pressure:.1%}, "
                f"Capital flow: {market_pressure.weighted_capital_flow:+.3f}, "
                f"Emotion: {market_pressure.dominant_emotion}"
            )
            mm_summary = (
                f"Short-term bias: {market_maker.short_term_bias}, "
                f"Long-term bias: {market_maker.long_term_bias}, "
                f"Strategy: {market_maker.preferred_strategy}, "
                f"Crowded side: {market_maker.crowded_side}"
            )
            prompt = build_game_theory_prompt(
                json.dumps(context.model_dump(mode="json"), ensure_ascii=False),
                population_summary,
                mm_summary,
            )
            result = await self._service.execute(prompt)
            logger.info(
                {
                    "message": "run_done",
                    "response": f"trap={result.trap_type.value} prob={result.trap_probability:.2f} bias={result.short_term_bias}",
                    "ai_service": "GameTheoristAgent",
                }
            )
            return result
        except Exception as exc:
            logger.warning("game_theorist_agent_failed: %r — using fallback", exc)
            return _FALLBACK
