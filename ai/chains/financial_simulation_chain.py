"""Financial market simulation chain.

Orchestrates all simulation agents in sequence:
  1. ScenarioGeneratorAgent    → OracleScenarioSet
  2. PopulationSimulationAgent → MarketPressureResult  (6 personality agents in parallel)
  3. MarketMakerAgent          → MarketMakerDecision
  4. GameTheoristAgent         → GameTheoryEvaluation
  5. SimulationReportAgent     → SimulationResult

MarketMaker (step 3) runs BEFORE GameTheorist (step 4): the game theorist
consumes the market maker's decision as input, so the two cannot be parallelized.
"""
from __future__ import annotations

import asyncio

from ai.agents.simulation.game_theorist_agent import GameTheoristAgent
from ai.agents.simulation.market_maker_agent import MarketMakerAgent
from ai.agents.simulation.population_simulation_agent import PopulationSimulationAgent
from ai.agents.simulation.scenario_generator_agent import ScenarioGeneratorAgent
from ai.agents.simulation.simulation_report_agent import SimulationReportAgent
from ai.schemas.simulation.personality import FinancialPersonalityProfile
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.schemas.simulation.simulation_result import SimulationResult
from core.domain.reporting import MarketSnapshot
from infra.libs.logger import get_logger
from utils.symbols import symbol_to_asset

logger = get_logger("ai.chains.financial_simulation")


def build_simulation_context(snapshot: MarketSnapshot) -> SimulationContext:
    """Convert a MarketSnapshot into a SimulationContext for the simulation chain."""
    latest = snapshot.latest_price
    previous = snapshot.previous_price
    latest_sentiment = snapshot.latest_sentiment
    prediction = snapshot.prediction
    warnings: list[str] = []

    if latest is None:
        warnings.append("No price data available")
        return SimulationContext(
            symbol=snapshot.symbol,
            asset=symbol_to_asset(snapshot.symbol),
            simulation_date=snapshot.report_date,
            latest_price=0.0,
            price_change_24h_pct=0.0,
            price_change_7d_pct=0.0,
            volatility=0.0,
            overall_sentiment=0.0,
            ml_prediction="NEUTRAL",
            ml_confidence=0.5,
        )

    price_change_7d = 0.0
    if previous and previous.close > 0:
        price_change_7d = ((latest.close - previous.close) / previous.close) * 100

    news_headlines: list[str] = []
    if snapshot.news:
        for item in snapshot.news[-3:]:
            snippet = item.content[:120].replace("\n", " ")
            news_headlines.append(snippet)

    return SimulationContext(
        symbol=snapshot.symbol,
        asset=symbol_to_asset(snapshot.symbol),
        simulation_date=snapshot.report_date,
        latest_price=latest.close,
        price_change_24h_pct=latest.price_change_pct,
        price_change_7d_pct=round(price_change_7d, 2),
        volatility=latest.volatility,
        overall_sentiment=latest_sentiment.overall_sentiment if latest_sentiment else 0.0,
        politics_sentiment=latest_sentiment.politics_sentiment if latest_sentiment else 0.0,
        fed_sentiment=latest_sentiment.fed_sentiment if latest_sentiment else 0.0,
        trader_sentiment=latest_sentiment.trader_sentiment if latest_sentiment else 0.0,
        bitcoin_sentiment=latest_sentiment.bitcoin_sentiment if latest_sentiment else 0.0,
        news_headlines=news_headlines,
        ml_prediction=prediction.predicted_direction.value if prediction else "NEUTRAL",
        ml_confidence=prediction.confidence if prediction else 0.5,
    )


class FinancialSimulationChain:
    """Runs the full market simulation pipeline from a MarketSnapshot."""

    def __init__(
        self,
        profiles: list[FinancialPersonalityProfile] | None = None,
    ) -> None:
        self._scenario_agent   = ScenarioGeneratorAgent()
        self._population_agent = PopulationSimulationAgent(profiles)
        self._market_maker     = MarketMakerAgent()
        self._game_theorist    = GameTheoristAgent()
        self._report_agent     = SimulationReportAgent()

    async def run(self, snapshot: MarketSnapshot) -> SimulationResult:
        """Run the full simulation pipeline from a MarketSnapshot."""
        warnings: list[str] = list(snapshot.warnings)

        logger.info(
            "simulation_chain_start symbol=%s date=%s",
            snapshot.symbol, snapshot.report_date,
        )

        context = build_simulation_context(snapshot)

        # Step 1: Generate scenarios first (used by personality agents)
        scenarios = await self._scenario_agent.run(context)
        context = context.model_copy(update={"scenarios": scenarios})

        # Step 2: Run all 6 personality agents in parallel
        market_pressure = await self._population_agent.run(context)

        # Step 3: Market maker first (game theorist depends on its output)
        market_maker = await self._market_maker.run(context, market_pressure)

        # Step 4: Game theorist uses market maker result
        game_theory = await self._game_theorist.run(context, market_pressure, market_maker)

        # Step 5: Compile final result
        result = await self._report_agent.run(
            context=context,
            market_pressure=market_pressure,
            scenarios=scenarios,
            game_theory=game_theory,
            market_maker=market_maker,
            warnings=warnings,
        )

        logger.info(
            "simulation_chain_done symbol=%s bias=%s confidence=%.2f",
            snapshot.symbol, result.final_short_term_bias, result.final_confidence,
        )
        return result
