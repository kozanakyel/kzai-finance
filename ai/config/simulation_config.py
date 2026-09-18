"""Default financial personality profiles — the archetype cohorts.

The six-archetype chain that consumed these directly was removed on 2026-09-18
(plan 016 stage 2); today ``ai/config/crowd_config.py`` reads them to size and
name the ledgered crowd's cohorts.

population_share values sum to 1.0.
capital_share values sum to 1.0.

Each ``description`` names the behavioral-finance bias(es) the archetype
embodies (Prospect Theory — Kahneman & Tversky, 1981; Asch conformity, 1951;
and the classic seven-bias taxonomy). NOTE: ``description`` is developer-facing
metadata only — it is NOT serialized into the LLM prompt. The behavioral model
the LLM actually reads lives in ``ai/prompts/simulation/persona_prompts.py``.
Keep the two in sync.
"""
from __future__ import annotations

from ai.schemas.simulation.personality import (
    FinancialPersonalityProfile,
    FinancialPersonalityType,
)

# Plan 014: which pages of the daily newspaper each archetype reads.
# Differential information exposure is a stated behavioral property of the
# cohort, exactly like its sensitivity traits above — the FOMO trader lives in
# the social feed, the whale reads the macro column and skips it. Keys must stay
# on the `NEWSPAPER_THEMES` set (ai/schemas/crypto/newspaper_digest.py); a
# section is in or out — intensity stays in the sensitivity traits.
PERSONALITY_NEWSPAPER_SECTIONS: dict[FinancialPersonalityType, tuple[str, ...]] = {
    FinancialPersonalityType.FOMO_TRADER: ("social_pulse", "market_analysis"),
    FinancialPersonalityType.METHODICAL_INVESTOR: (
        "macro_economic",
        "technical_trading",
        "market_analysis",
    ),
    FinancialPersonalityType.WHALE_ACCUMULATOR: (
        "macro_economic",
        "regulatory_political",
    ),
    FinancialPersonalityType.CAUTIOUS_INVESTOR: (
        "regulatory_political",
        "macro_economic",
        "geopolitical_global",
    ),
    FinancialPersonalityType.SPECULATOR: ("technical_trading", "market_analysis"),
    FinancialPersonalityType.PANIC_SELLER: (
        "social_pulse",
        "regulatory_political",
        "geopolitical_global",
    ),
}

DEFAULT_PERSONALITY_PROFILES: list[FinancialPersonalityProfile] = [
    FinancialPersonalityProfile(
        type=FinancialPersonalityType.FOMO_TRADER,
        population_share=0.25,
        capital_share=0.10,
        risk_tolerance=0.85,
        news_sensitivity=0.95,
        technical_sensitivity=0.30,
        sentiment_sensitivity=0.90,
        description=(
            "Reacts to social media hype and short-term price spikes. "
            "Enters positions late, prone to buying tops. High emotional volatility. "
            "Biases: Herd Mentality (Asch, 1951) + Recency Bias + Overconfidence in euphoria."
        ),
    ),
    FinancialPersonalityProfile(
        type=FinancialPersonalityType.METHODICAL_INVESTOR,
        population_share=0.20,
        capital_share=0.30,
        risk_tolerance=0.30,
        news_sensitivity=0.50,
        technical_sensitivity=0.80,
        sentiment_sensitivity=0.40,
        description=(
            "Research-driven, long time horizon, strict risk limits. "
            "Slow to act but steady. Rarely panic-sells. "
            "Bias-resistant: disciplined process counters Overconfidence, Herd Mentality and Recency Bias."
        ),
    ),
    FinancialPersonalityProfile(
        type=FinancialPersonalityType.WHALE_ACCUMULATOR,
        population_share=0.03,
        capital_share=0.35,
        risk_tolerance=0.40,
        news_sensitivity=0.70,
        technical_sensitivity=0.90,
        sentiment_sensitivity=0.50,
        description=(
            "Large capital, strategic entries and exits. Moves markets. "
            "Often acts contrarian to retail crowd. Patient accumulation style. "
            "Largely bias-immune: profits by exploiting retail Herd Mentality and FOMO."
        ),
    ),
    FinancialPersonalityProfile(
        type=FinancialPersonalityType.CAUTIOUS_INVESTOR,
        population_share=0.30,
        capital_share=0.15,
        risk_tolerance=0.15,
        news_sensitivity=0.60,
        technical_sensitivity=0.50,
        sentiment_sensitivity=0.50,
        description=(
            "Defensive posture. Prioritizes capital preservation. "
            "Holds cash in uncertainty. Responds slowly to positive news. "
            "Biases: Ambiguity Aversion (Prospect Theory) + Loss Aversion (~2:1 pain-to-gain)."
        ),
    ),
    FinancialPersonalityProfile(
        type=FinancialPersonalityType.SPECULATOR,
        population_share=0.15,
        capital_share=0.07,
        risk_tolerance=0.90,
        news_sensitivity=0.40,
        technical_sensitivity=0.95,
        sentiment_sensitivity=0.60,
        description=(
            "Short-term, chart-driven, high leverage. Trades breakouts and momentum. "
            "High turnover, willing to take large losses for large gains. "
            "Biases: Overconfidence Bias + Anchoring Bias (fixates on chart levels)."
        ),
    ),
    FinancialPersonalityProfile(
        type=FinancialPersonalityType.PANIC_SELLER,
        population_share=0.07,
        capital_share=0.03,
        risk_tolerance=0.95,
        news_sensitivity=0.90,
        technical_sensitivity=0.20,
        sentiment_sensitivity=0.95,
        description=(
            "Sells quickly on any negative signal. Amplifies downward moves. "
            "Re-enters at higher prices after panic subsides. "
            "Biases: Loss Aversion (Kahneman & Tversky, 1981) + Recency Bias (extrapolates the drop)."
        ),
    ),
]
