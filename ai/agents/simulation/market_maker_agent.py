"""Agent modeling simulated market maker incentives."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.prompts.simulation.market_maker_prompt import build_market_maker_prompt
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.services.simulation.market_maker_service import MarketMakerService
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.simulation.market_maker")

_FALLBACK = MarketMakerDecision(
    short_term_bias="neutral",
    long_term_bias="neutral",
    preferred_strategy="Insufficient data for market maker model.",
    liquidity_hunt_zone="Unknown",
    utility_score=0.0,
    risk_to_strategy="Analysis unavailable",
    crowded_side="unknown",
)


class MarketMakerAgent:
    """Models simulated market maker incentives based on population pressure."""

    def __init__(self, config: LLMModelServiceConfig | None = None) -> None:
        self._config = config or AI_SETTINGS.MARKET_MAKER_CONFIG
        self._service = MarketMakerService(self._config)

    @traceable(
        run_type="chain",
        name="market_maker_agent",
        tags=["market_maker_agent"],
        metadata={"version": "1.0"},
    )
    async def run(
        self,
        context: SimulationContext,
        market_pressure: MarketPressureResult,
    ) -> MarketMakerDecision:
        try:
            population_summary = (
                f"Buy pressure: {market_pressure.total_buy_pressure:.1%}, "
                f"Sell pressure: {market_pressure.total_sell_pressure:.1%}, "
                f"Hold: {market_pressure.total_hold_percentage:.1%}, "
                f"Capital flow: {market_pressure.weighted_capital_flow:+.3f}, "
                f"Dominant emotion: {market_pressure.dominant_emotion}, "
                f"Net bias: {market_pressure.net_market_bias}"
            )
            prompt = build_market_maker_prompt(
                json.dumps(context.model_dump(mode="json"), ensure_ascii=False),
                population_summary,
            )
            result = await self._service.execute(prompt)
            logger.info(
                {
                    "message": "run_done",
                    "response": f"short_bias={result.short_term_bias} crowded={result.crowded_side} utility={result.utility_score:.2f}",
                    "ai_service": "MarketMakerAgent",
                }
            )
            return result
        except Exception as exc:
            logger.warning("market_maker_agent_failed: %r — using fallback", exc)
            return _FALLBACK
