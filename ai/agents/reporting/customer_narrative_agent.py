"""Agent producing the customer report's prose sections (plan 011)."""
from __future__ import annotations

import json

from ai.config.ai_settings import AI_SETTINGS
from ai.prompts.reporting.customer_narrative_prompt import build_customer_narrative_prompt
from ai.schemas.reporting.customer_narrative import CustomerNarrative
from ai.services.reporting.customer_narrative_service import CustomerNarrativeService
from infra.libs.logger import get_logger

logger = get_logger("ai.agents.reporting.customer_narrative")


class CustomerNarrativeAgent:
    """One LLM call: facts dict → English narrative. Never raises.

    The fallback is a deterministic template over the same facts, flagged
    ``fallback=True`` so the renderer can mark the report as auto-generated
    prose — a bad LLM day still produces a complete, honest PDF.
    """

    def __init__(self, service: CustomerNarrativeService | None = None) -> None:
        self._service = service or CustomerNarrativeService(
            AI_SETTINGS.CUSTOMER_NARRATIVE_CONFIG
        )

    async def run(self, facts: dict) -> CustomerNarrative:
        prompt = build_customer_narrative_prompt(
            json.dumps(facts, ensure_ascii=False)
        )
        try:
            return await self._service.execute(prompt)
        except Exception as exc:
            logger.warning(
                "customer_narrative failed: %r — returning template fallback", exc
            )
            return _template_narrative(facts)


def _fmt(value: object, suffix: str = "") -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.2f}{suffix}"
    return f"{value}{suffix}"


def _template_narrative(facts: dict) -> CustomerNarrative:
    """Deterministic English prose from the facts — no LLM, no invented numbers."""
    symbol = facts.get("symbol", "?")
    price = facts.get("price") or {}
    sim = facts.get("llm_simulation")
    eng = facts.get("numeric_engine")

    parts = [
        f"{symbol} closed at {_fmt(price.get('latest_close'))} "
        f"({_fmt(price.get('change_1d_pct'), '%')} on the day)."
    ]
    if sim:
        parts.append(
            f"The LLM behavioral simulation reads {sim.get('short_term_bias', 'n/a')} short-term "
            f"at confidence {_fmt(sim.get('confidence'))}."
        )
    if eng:
        parts.append(
            f"The numeric population engine reads {eng.get('direction', 'n/a')} "
            f"at agreement {_fmt(eng.get('confidence'))} over {eng.get('n_replications', '?')} replications."
        )

    simulation_reading = ""
    if sim:
        mm = sim.get("market_maker") or {}
        gt = sim.get("game_theory") or {}
        simulation_reading = (
            f"Population pressure: buy {_fmt(sim.get('buy_pressure'))}, "
            f"sell {_fmt(sim.get('sell_pressure'))}, hold {_fmt(sim.get('hold_pct'))}; "
            f"dominant emotion {sim.get('dominant_emotion', 'n/a')}; "
            f"herding intensity {_fmt(sim.get('herding_intensity'))}. "
            f"Market-maker model: crowded side {mm.get('crowded_side', 'n/a')}; "
            f"strategy: {mm.get('preferred_strategy') or 'n/a'}; "
            f"liquidity-hunt zone: {mm.get('liquidity_hunt_zone') or 'n/a'}. "
            f"Game theory: trap type {gt.get('trap_type', 'n/a')} "
            f"at probability {_fmt(gt.get('trap_probability'))}; "
            f"dominant group {gt.get('dominant_group') or 'n/a'}."
        )

    engine_reading = ""
    if eng:
        engine_reading = (
            f"The numeric engine verdict is {eng.get('direction', 'n/a')} "
            f"(agreement {_fmt(eng.get('confidence'))} of {eng.get('n_replications', '?')} replications; "
            f"theta source: {eng.get('theta_source', 'n/a')})."
        )

    missing = facts.get("missing") or []
    risk_bits = [
        "Automatically generated summary (narrative service unavailable); figures are quoted directly from stored records.",
        "Simulated research output — not financial advice.",
    ]
    track = facts.get("track_record") or {}
    if track.get("small_sample_caveat"):
        risk_bits.append("Track-record sample is below the credibility threshold of 30 evaluated days.")

    return CustomerNarrative(
        executive_summary=" ".join(parts),
        market_reading=(
            (facts.get("sentiment") or {}).get("analyst_explanation")
            or "Sentiment commentary is not available for this date."
        ),
        simulation_reading=simulation_reading or "No LLM simulation run is stored for this date.",
        engine_reading=engine_reading or "No numeric engine forecast is stored for this date.",
        observations=[f"Data not available: {m}" for m in missing],
        recommendations=[
            "Verify the stored invalidation conditions before relying on any single day's verdict."
        ],
        risk_note=" ".join(risk_bits),
        language="en",
        fallback=True,
    )
