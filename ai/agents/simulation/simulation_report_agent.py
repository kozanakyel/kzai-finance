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

#: The only bias labels the weighted vote can read. Order is presentation-only —
#: it must never decide a tie (see `_weighted_bias_vote`).
VALID_BIASES: tuple[str, ...] = ("bullish", "bearish", "neutral")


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
        final_short_term, short_unknown = self._weighted_bias_vote(
            [
                (market_pressure.net_market_bias, 0.40),
                (game_theory.short_term_bias, 0.35),
                (market_maker.short_term_bias, 0.25),
            ]
        )
        final_medium_term, medium_unknown = self._weighted_bias_vote(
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
        unparsed = self._unparsed_bias_warning(short_unknown + medium_unknown)
        if unparsed:
            all_warnings.append(unparsed)
            logger.warning(
                {
                    "message": "unparsed_bias_label",
                    "response": ", ".join(sorted(set(short_unknown + medium_unknown))),
                    "ai_service": "SimulationReportAgent",
                }
            )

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
    def _unparsed_bias_warning(unknown: list[str]) -> str:
        """Disclose vote labels the aggregator could not read.

        A dropped label is a *silent* loss of a weighted opinion: the vote still
        returns a verdict, computed from whatever survived. The run has to admit
        that, the same way a degraded population does.
        """
        if not unknown:
            return ""
        labels = ", ".join(repr(u) for u in sorted(set(unknown)))
        return (
            f"Unreadable bias label(s) {labels} were dropped from the weighted vote. "
            f"Expected one of {', '.join(VALID_BIASES)}. The verdict below was decided "
            f"by the remaining votes only — treat its direction as unsupported."
        )

    @staticmethod
    def _weighted_bias_vote(
        bias_weights: list[tuple[str, float]],
    ) -> tuple[str, list[str]]:
        """Weighted vote over bias labels → (verdict, unreadable labels).

        Two rules earn their keep here, both learned from runs 2026-08-15..28
        where this returned "bullish" twelve times out of twelve:

        1. **A tie never yields a direction.** The old implementation ended in
           ``max(scores, key=...)``, which returns the *first* key at the maximum
           — and "bullish" was first in the dict literal. So bullish won every
           tie, including the all-zero tie that happens when nothing parses. A
           tie means the voters disagree; the honest reading of that is neutral.
        2. **An unreadable label is reported, not swallowed.** ``"up"``, ``"long"``
           or ``"positive"`` from a drifting LLM schema used to vanish silently
           and leave a confident verdict standing on no votes at all.
        """
        scores = {bias: 0.0 for bias in VALID_BIASES}
        unknown: list[str] = []

        for bias, weight in bias_weights:
            label = str(bias or "").strip().lower()
            if label in scores:
                scores[label] += weight
            else:
                unknown.append(str(bias))

        top = max(scores.values())
        # Float tolerance: 0.35 + 0.25 must compare equal to 0.60.
        leaders = [b for b in VALID_BIASES if scores[b] >= top - 1e-9]
        verdict = leaders[0] if len(leaders) == 1 else "neutral"
        return verdict, unknown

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
