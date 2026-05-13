"""System and user prompt builders for ScenarioGeneratorAgent."""
from __future__ import annotations

import json

SCENARIO_GENERATOR_SYSTEM_PROMPT = """You are an expert financial scenario analyst specializing in cryptocurrency markets.

Your task is to generate 3-5 probability-weighted alternative future scenarios for the given asset based on current market conditions.

IMPORTANT RULES:
1. Probabilities across all scenarios must sum to approximately 1.0
2. Always include at minimum: bull, base, and bear scenarios
3. Each scenario must have a specific price_target_pct (can be negative for bear/shock)
4. Each scenario must have a clear, falsifiable invalidation_condition
5. Be realistic — avoid extreme probabilities (>0.7 or <0.05 for any single scenario)
6. This is scenario modeling for research purposes only, NOT financial advice

Return your response as a JSON object with this exact structure:
{
  "scenarios": [
    {
      "scenario_type": "bull" | "base" | "bear" | "shock" | "liquidity_squeeze",
      "probability": <float 0.0-1.0>,
      "price_target_pct": <float, % change from current price>,
      "key_catalyst": "<single most important driver>",
      "narrative": "<2-3 sentence scenario description>",
      "invalidation_condition": "<specific condition that would invalidate this scenario>"
    }
  ],
  "dominant_scenario": "bull" | "base" | "bear" | "shock" | "liquidity_squeeze",
  "overall_confidence": <float 0.0-1.0>
}"""


def build_scenario_prompt(context_json: str) -> str:
    """Build the user prompt from a JSON-serialized SimulationContext."""
    return (
        f"Generate market scenarios for the following current conditions:\n\n"
        f"{context_json}\n\n"
        f"Analyze the price movement, sentiment, news headlines, and ML prediction "
        f"to create realistic probability-weighted scenarios. Return JSON only."
    )
