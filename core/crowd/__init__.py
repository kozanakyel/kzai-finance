"""core.crowd — the BTC arena: pure arithmetic for the ledgered crowd (plan 015).

The people, their ties, attention, words and memory are the society layer
(``core/society``); this package gives them wallets and turns their decisions into
ledgered orders, the verdict, the market-maker book and the payoff matrix.

Nothing here does I/O or calls a model. A stored day replays through these
functions at zero cost, which is the property the whole design rests on.
"""
from __future__ import annotations

from core.crowd.aggregate import (
    DEFAULT_IMPACT_COEFFICIENT,
    DEFAULT_SHOCKS_PCT,
    DEFAULT_VERDICT_MARGIN,
    aggregate_flows,
    belief_balance,
    cohort_flows,
    crowd_implied_move_pct,
    forced_flows,
    trap_side,
    update_market_maker,
    verdict_from_flow,
)
from core.crowd.attention import alarmed, is_bored, look_probability, looks_today
from core.crowd.calendar import run_mode, settled_day
from core.crowd.experience import experience_facts
from core.crowd.income import apply_deposit, deposit_for, income_from_traits
from core.crowd.ledger import (
    DEFAULT_FEE_BPS,
    MIN_ORDER_USD,
    apply_order,
    initial_state,
    mark_to_market,
    order_capacity,
    personal_spec,
)
from core.crowd.reflexes import (
    ReflexFill,
    apply_standing_orders,
    disarm_reflex,
    effective_reflexes,
    evaluate_reflexes,
    rearm_reflexes,
    reflexes_from_traits,
    standing_orders_block,
)

__all__ = [
    "alarmed",
    "experience_facts",
    "is_bored",
    "look_probability",
    "looks_today",
    "ReflexFill",
    "apply_deposit",
    "apply_standing_orders",
    "deposit_for",
    "disarm_reflex",
    "effective_reflexes",
    "evaluate_reflexes",
    "income_from_traits",
    "rearm_reflexes",
    "reflexes_from_traits",
    "standing_orders_block",
    "DEFAULT_FEE_BPS",
    "DEFAULT_IMPACT_COEFFICIENT",
    "DEFAULT_SHOCKS_PCT",
    "DEFAULT_VERDICT_MARGIN",
    "aggregate_flows",
    "belief_balance",
    "cohort_flows",
    "apply_order",
    "crowd_implied_move_pct",
    "forced_flows",
    "initial_state",
    "mark_to_market",
    "MIN_ORDER_USD",
    "order_capacity",
    "personal_spec",
    "run_mode",
    "settled_day",
    "trap_side",
    "update_market_maker",
    "verdict_from_flow",
]
