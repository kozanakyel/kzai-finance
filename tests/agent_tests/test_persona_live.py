"""One live persona call per pool model — COST tier, real money (~$0.003 total).

Proves the pool still answers the contract end to end: valid JSON, a named
trigger, an action the ledger can execute. Run with `pytest --run-cost`.
"""
from __future__ import annotations

from datetime import date

import pytest

from app.config.ai_settings import AI_SETTINGS
from app.crowd.config import ARCHETYPE_LIMITS, MODEL_POOL_ORDER
from app.crowd.population_builder import build_population
from app.crowd.wallets import initial_state
from app.finance.ledger import apply_order
from app.finance.models import OrderSide
from app.people.agent import PersonaAgent

pytestmark = pytest.mark.cost


def _safe(text: str) -> str:
    return str(text).encode("ascii", "replace").decode()


def _live_pool() -> list[str]:
    """The pool minus providers that are gone (groq since 2026-10-08). ``MODEL_POOL_ORDER``
    keeps them so ``crowd-v1`` still equals what ``build_population`` mints; a row naming
    one is a flagged HOLD in the chain, not a call, so there is nothing live to test."""
    live = []
    for key in MODEL_POOL_ORDER:
        try:
            AI_SETTINGS.persona_config(key)
        except ValueError:
            continue
        live.append(key)
    return live


@pytest.mark.parametrize("model_key", _live_pool())
async def test_each_pool_model_answers_the_persona_contract(model_key: str) -> None:
    pop = build_population("live-test")
    persona = next(p for p in pop if p.model_key == model_key)
    state = initial_state(persona, 75_000.0)
    agent = PersonaAgent(persona)
    payload = {
        "me": {"code": persona.persona_code, "archetype": persona.archetype,
               "backstory": persona.traits["backstory"], "loss_tolerance_pct": persona.traits["loss_tolerance_pct"],
               "patience_days": persona.traits["patience_days"], "leverage": persona.traits["leverage"], "cooling_off": False},
        "market": {"date": "2026-09-15", "close": 75584.18, "price_change_24h_pct": -3.31, "price_change_7d_pct": -3.65,
                   "rsi": 44.1, "volatility": 2.9, "vol_regime": "normal"},
        "sentiment": {"overall": -0.08, "trader": 0.45, "bitcoin": 0.1, "fed": -0.55, "politics": 0.2},
        "my_pages": {"macro_economic": "FOMC hiked 25bp; markets absorbing."},
        "social": None,
        "wallet": {"cash_usd": state.cash_usd, "units": state.units, "avg_entry": state.avg_entry,
                   "unrealized_pnl_pct": state.unrealized_pnl_pct, "realized_pnl_usd": 0.0, "equity_usd": state.equity_usd,
                   "drawdown_pct": 0.0, "days_in_position": 0, "losing_streak": 0, "regret_flag": False, "mood": "neutral"},
        "my_journal": [],
    }
    try:
        result = await agent.run(payload)
    finally:
        await agent.aclose()
    print(f"\n{model_key} {persona.persona_code}: {_safe(result.decision.model_dump_json())[:300]}")
    assert result.decision.is_fallback is False, result.decision.fallback_reason
    assert result.decision.action in (OrderSide.BUY, OrderSide.SELL, OrderSide.HOLD)
    assert result.decision.trigger
    assert result.tokens_in > 0 and result.cost_usd >= 0
    after, order = apply_order(state, result.decision, 75_584.18, ARCHETYPE_LIMITS[persona.archetype], date(2026, 9, 15))
    assert after.equity_usd > 0
