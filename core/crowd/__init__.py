"""core.crowd — pure arithmetic for the ledgered crowd (plan 015).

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
from core.crowd.attention import attention_from_traits, is_bored, look_probability, looks_today
from core.crowd.calendar import run_mode, settled_day
from core.crowd.experience import beliefs_grounded, experience_facts
from core.crowd.messages import build_feed, group_members, messages_from_decision, social_from_traits, top_posts
from core.crowd.income import apply_deposit, deposit_for, income_from_traits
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
from core.crowd.ledger import (
    DEFAULT_FEE_BPS,
    MIN_ORDER_USD,
    apply_order,
    initial_state,
    mark_to_market,
    order_capacity,
    personal_spec,
)

__all__ = [
    "attention_from_traits",
    "beliefs_grounded",
    "experience_facts",
    "build_feed",
    "group_members",
    "is_bored",
    "look_probability",
    "looks_today",
    "messages_from_decision",
    "social_from_traits",
    "top_posts",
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
