"""Population simulation agent — pure math aggregation, zero LLM calls."""
from __future__ import annotations

import asyncio

from langsmith import traceable

from ai.agents.simulation.financial_personality_agent import FinancialPersonalityAgent
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.personality import (
    FinancialPersonalityProfile,
    MarketAction,
    PersonalityDecision,
)
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.simulation_context import SimulationContext
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.simulation.population")


class PopulationSimulationAgent:
    """Runs all personality agents in parallel and aggregates their decisions.

    NO LLM CALLS in this agent. All logic is pure math using the
    Impact = population_share × capital_share × confidence formula.
    """

    def __init__(
        self,
        profiles: list[FinancialPersonalityProfile] | None = None,
    ) -> None:
        self._profiles = profiles or DEFAULT_PERSONALITY_PROFILES
        self._personality_agents = [
            FinancialPersonalityAgent(profile) for profile in self._profiles
        ]

    @traceable(
        run_type="chain",
        name="population_simulation_agent",
        tags=["population_simulation"],
        metadata={"version": "1.0"},
    )
    async def run(self, context: SimulationContext) -> MarketPressureResult:
        logger.info(
            "population_simulation_start symbol=%s agents=%d",
            context.symbol, len(self._personality_agents),
        )

        # All 6 personality agents run in parallel
        decisions: list[PersonalityDecision] = await asyncio.gather(
            *[agent.run(context) for agent in self._personality_agents],
            return_exceptions=False,
        )

        result = self._compute_aggregates(decisions)
        logger.info(
            {
                "message": "run_done",
                "response": f"bias={result.net_market_bias} strength={result.bias_strength:.2f} flow={result.weighted_capital_flow:.3f}",
                "ai_service": "PopulationSimulationAgent",
            }
        )
        return result

    def _compute_aggregates(self, decisions: list[PersonalityDecision]) -> MarketPressureResult:
        total_impact = sum(d.market_impact for d in decisions) or 1.0

        buy_impact  = sum(d.market_impact for d in decisions if d.action == MarketAction.BUY)
        sell_impact = sum(d.market_impact for d in decisions if d.action == MarketAction.SELL)
        hold_impact = sum(d.market_impact for d in decisions if d.action == MarketAction.HOLD)

        buy_pressure  = buy_impact  / total_impact
        sell_pressure = sell_impact / total_impact
        hold_pct      = hold_impact / total_impact

        weighted_flow = sum(
            d.market_impact * d.capital_flow_score for d in decisions
        ) / total_impact

        # Net bias
        if buy_pressure > sell_pressure + 0.10:
            net_bias = "bullish"
            bias_strength = min((buy_pressure - sell_pressure) / (buy_pressure + sell_pressure + 0.001), 1.0)
        elif sell_pressure > buy_pressure + 0.10:
            net_bias = "bearish"
            bias_strength = min((sell_pressure - buy_pressure) / (buy_pressure + sell_pressure + 0.001), 1.0)
        else:
            net_bias = "neutral"
            bias_strength = 0.0

        # Dominant emotion
        if buy_pressure > 0.55 and weighted_flow > 0.1:
            dominant_emotion = "greed"
        elif sell_pressure > 0.55 and weighted_flow < -0.1:
            dominant_emotion = "fear"
        elif hold_pct > 0.50:
            dominant_emotion = "uncertainty"
        else:
            dominant_emotion = "neutral"

        return MarketPressureResult(
            total_buy_pressure=round(buy_pressure, 4),
            total_sell_pressure=round(sell_pressure, 4),
            total_hold_percentage=round(hold_pct, 4),
            weighted_capital_flow=round(max(-1.0, min(1.0, weighted_flow)), 4),
            dominant_emotion=dominant_emotion,
            net_market_bias=net_bias,
            bias_strength=round(bias_strength, 4),
            decisions=decisions,
            total_market_impact=round(total_impact, 6),
        )
