"""Agent that compiles all simulation outputs into a final SimulationResult."""
from __future__ import annotations

from datetime import datetime

from langsmith import traceable

from ai.schemas.simulation.game_theory import GameTheoryEvaluation
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.scenario import OracleScenarioSet
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.schemas.simulation.simulation_result import SimulationResult
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.simulation.report")


class SimulationReportAgent:
    """Compiles outputs from all simulation agents into a final SimulationResult.

    No LLM calls — pure aggregation and synthesis logic.
    The final bias is determined by a weighted vote across:
    - market_pressure.net_market_bias (weight 0.40)
    - game_theory.short_term_bias (weight 0.35)
    - market_maker.short_term_bias (weight 0.25)
    """

    @traceable(
        run_type="chain",
        name="simulation_report_agent",
        tags=["simulation_report"],
        metadata={"version": "1.0"},
    )
    async def run(
        self,
        context: SimulationContext,
        market_pressure: MarketPressureResult,
        scenarios: OracleScenarioSet,
        game_theory: GameTheoryEvaluation,
        market_maker: MarketMakerDecision,
        warnings: list[str] | None = None,
    ) -> SimulationResult:
        final_short_term = self._weighted_bias_vote(
            [
                (market_pressure.net_market_bias, 0.40),
                (game_theory.short_term_bias, 0.35),
                (market_maker.short_term_bias, 0.25),
            ]
        )
        final_medium_term = self._weighted_bias_vote(
            [
                (market_pressure.net_market_bias, 0.25),
                (game_theory.short_term_bias, 0.20),
                (market_maker.long_term_bias, 0.55),
            ]
        )
        final_confidence = round(
            (market_pressure.bias_strength * 0.40)
            + (game_theory.trap_probability * 0.20 if game_theory.trap_type.value != "none" else 0.0)
            + (market_maker.utility_score * 0.40),
            4,
        )
        invalidation = self._derive_invalidation(context, game_theory, market_maker)
        risk_warning = self._derive_risk_warning(game_theory, market_pressure)

        all_warnings = list(warnings or [])
        degraded = self._fallback_warning(market_pressure)
        if degraded:
            all_warnings.append(degraded)

        result = SimulationResult(
            symbol=context.symbol,
            simulation_date=context.simulation_date,
            market_pressure=market_pressure,
            scenarios=scenarios,
            game_theory=game_theory,
            market_maker=market_maker,
            final_short_term_bias=final_short_term,
            final_medium_term_bias=final_medium_term,
            final_confidence=min(1.0, final_confidence),
            invalidation_condition=invalidation,
            risk_warning=risk_warning,
            generated_at=datetime.utcnow(),
            warnings=all_warnings,
            # Echoed so the persisted run can be scored against the XGBoost
            # baseline without rejoining prices or predictions.
            ml_prediction=context.ml_prediction,
            ml_confidence=context.ml_confidence,
            latest_price=context.latest_price,
        )
        logger.info(
            {
                "message": "run_done",
                "response": f"short={final_short_term} medium={final_medium_term} confidence={final_confidence:.2f}",
                "ai_service": "SimulationReportAgent",
            }
        )
        return result

    @staticmethod
    def _fallback_warning(market_pressure: MarketPressureResult) -> str:
        """Report cohorts that never answered, so the run discloses its own gaps.

        A fallback decision carries `market_impact=0.0`, so the cohort's capital
        drops out of the pressure aggregate entirely and the remaining cohorts are
        renormalised over a smaller base. It still counts toward `N` in the
        headcount herding measures, pulling them toward zero. Neither effect is
        visible in the numbers themselves — hence this warning.
        """
        missing = [
            d.personality_type.value for d in market_pressure.decisions if d.is_fallback
        ]
        if not missing:
            return ""
        return (
            f"Degraded population: {len(missing)} of {len(market_pressure.decisions)} "
            f"archetypes did not return a decision ({', '.join(missing)}). Their capital "
            f"is absent from the pressure aggregate and they dilute the herding measures; "
            f"treat this run's confidence as overstated."
        )

    @staticmethod
    def _weighted_bias_vote(bias_weights: list[tuple[str, float]]) -> str:
        scores = {"bullish": 0.0, "bearish": 0.0, "neutral": 0.0}
        for bias, weight in bias_weights:
            b = bias.lower()
            if b in scores:
                scores[b] += weight
        return max(scores, key=lambda k: scores[k])

    @staticmethod
    def _derive_invalidation(
        context: SimulationContext,
        game_theory: GameTheoryEvaluation,
        market_maker: MarketMakerDecision,
    ) -> str:
        parts = []
        if game_theory.trap_type.value != "none":
            parts.append(f"{game_theory.trap_type.value.replace('_', ' ')} materializes")
        if market_maker.risk_to_strategy:
            parts.append(market_maker.risk_to_strategy)
        # overall_sentiment is None when no sentiment row exists — missing data
        # cannot diverge from anything, so the divergence clause needs a value.
        if (
            context.ml_prediction == "UP"
            and context.overall_sentiment is not None
            and context.overall_sentiment < -0.3
        ):
            parts.append("sentiment diverges further from technical signal")
        return "; ".join(parts) if parts else "Major regime change in macro or technical structure"

    @staticmethod
    def _derive_risk_warning(
        game_theory: GameTheoryEvaluation,
        market_pressure: MarketPressureResult,
    ) -> str:
        warnings = []
        if game_theory.trap_probability > 0.5:
            warnings.append(
                f"High trap probability ({game_theory.trap_probability:.0%}) — "
                f"{game_theory.trap_type.value.replace('_', ' ')} risk elevated"
            )
        if market_pressure.dominant_emotion == "greed" and market_pressure.bias_strength > 0.7:
            warnings.append("Extreme greed — contrarian risk high")
        elif market_pressure.dominant_emotion == "fear" and market_pressure.total_sell_pressure > 0.7:
            warnings.append("Panic selling detected — capitulation risk")
        if market_pressure.total_hold_percentage > 0.6:
            warnings.append("High uncertainty — majority of capital on sidelines")
        return " | ".join(warnings) if warnings else "Standard market risk conditions apply."
