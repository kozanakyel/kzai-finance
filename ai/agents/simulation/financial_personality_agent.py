"""Agent that simulates a single financial personality type's trading decision."""
from __future__ import annotations

import json

from langsmith import traceable

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.prompts.simulation.personality_prompts import (
    PERSONALITY_SYSTEM_PROMPTS,
    build_personality_prompt,
)
from ai.schemas.simulation.personality import (
    FinancialPersonalityProfile,
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
)
from ai.schemas.simulation.simulation_context import SimulationContext
from ai.services.simulation.personality_decision_service import PersonalityDecisionService
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.simulation.personality")


class FinancialPersonalityAgent:
    """Simulates one financial personality type making a market decision.

    Each agent instance is bound to a specific personality profile.
    All 6 agents run in parallel via asyncio.gather() in PopulationSimulationAgent.
    """

    def __init__(
        self,
        profile: FinancialPersonalityProfile,
        config: LLMModelServiceConfig | None = None,
    ) -> None:
        self.profile = profile
        base_config = config or AI_SETTINGS.PERSONALITY_AGENT_CONFIG

        system_prompt = PERSONALITY_SYSTEM_PROMPTS.get(
            profile.type.value,
            PERSONALITY_SYSTEM_PROMPTS["methodical_investor"],
        )
        personalized_config = LLMModelServiceConfig(
            service=base_config.service,
            system_prompt=system_prompt,
            model=base_config.model,
            max_tokens=base_config.max_tokens,
            response_format=base_config.response_format,
        )
        self._service = PersonalityDecisionService(
            config=personalized_config,
            personality_type=profile.type,
        )

    @traceable(
        run_type="chain",
        name="financial_personality_agent",
        tags=["financial_personality"],
        metadata={"version": "1.0"},
    )
    async def run(self, context: SimulationContext) -> PersonalityDecision:
        """Return a trading decision for this personality type given the market context."""
        try:
            context_data = context.model_dump(mode="json")
            context_data["personality_profile"] = {
                "population_share": self.profile.population_share,
                "capital_share": self.profile.capital_share,
                "risk_tolerance": self.profile.risk_tolerance,
                "news_sensitivity": self.profile.news_sensitivity,
                "technical_sensitivity": self.profile.technical_sensitivity,
                "sentiment_sensitivity": self.profile.sentiment_sensitivity,
            }
            # Plan 014: this cohort reads only ITS pages of the daily newspaper.
            # The full digest is removed so differential exposure is real — the
            # FOMO trader must not see the macro column it canonically ignores.
            # (Scenario/MM/GT agents serialize the full context and see it all.)
            full_digest = context_data.pop("newspaper_digest", None)
            if full_digest is not None:
                from ai.config.simulation_config import PERSONALITY_NEWSPAPER_SECTIONS

                sections = PERSONALITY_NEWSPAPER_SECTIONS.get(self.profile.type, ())
                slice_ = {
                    theme: full_digest[theme]
                    for theme in sections
                    if full_digest.get(theme) is not None
                }
                context_data["newspaper_sections"] = slice_ or None
            else:
                # null = no paper today — missing data, not a quiet news day.
                context_data["newspaper_sections"] = None
            prompt = build_personality_prompt(
                json.dumps(context_data, ensure_ascii=False)
            )
            decision = await self._service.execute(prompt)
            # capital_share is this cohort's share of TOTAL market capital (the
            # shares sum to 1.0 across archetypes), so it already accounts for how
            # many members the cohort has. Multiplying by population_share as well
            # would square the population weighting and penalise a cohort for being
            # small — it put whales (3% of participants, 35% of capital) at 6.9% of
            # price impact, below cautious investors. population_share stays a live
            # field: the LLM reads it as context, it is not an impact multiplier.
            decision.market_impact = self.profile.capital_share * decision.confidence
            logger.info(
                {
                    "message": "run_done",
                    "response": f"action={decision.action.value} confidence={decision.confidence:.2f} impact={decision.market_impact:.5f}",
                    "ai_service": "FinancialPersonalityAgent",
                }
            )
            return decision
        except Exception as exc:
            logger.warning(
                "personality_agent_failed type=%s: %r — returning HOLD fallback",
                self.profile.type.value, exc,
            )
            return PersonalityDecision(
                personality_type=self.profile.type,
                action=MarketAction.HOLD,
                confidence=0.0,
                capital_flow_score=0.0,
                reasoning=f"Agent error: {exc!r}",
                market_impact=0.0,
                # Flagged so the aggregate and the persisted run record that this
                # cohort never answered, rather than presenting it as a real HOLD.
                is_fallback=True,
            )
