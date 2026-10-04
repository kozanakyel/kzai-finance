"""Reflexes: standing orders and schedules that run before anyone is asked (plan 019 stage 2).

Four mechanisms, all arithmetic, all from the person's own numbers:

* **stop**: unrealized P&L at or below ``-stop_loss_pct`` sells ``stop_sell_pct`` of holdings.
* **target**: unrealized P&L at or above ``take_profit_pct`` sells ``take_profit_sell_pct``.
  No red day required — the all-HOLD diagnosis of 2026-09-30 (FOMO up 3–5% with $6 cash).
* **rebalance**: the BTC weight of equity left ``target ± band`` -> trade back to the target.
* **dca**: on the scheduled weekday, buy a fixed share of cash (or a fixed amount).

One order per person per day (plan decision): the first mechanism that applies, in the
order above, is the day's order; the model is not asked that day and the person reads
an automatic journal line tomorrow. Nothing here calls a model or does I/O.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel

from core.crowd.ledger import MIN_ORDER_USD
from core.domain.crowd import OrderSide, PersonaDecision, PersonaState, StandingOrder
from core.domain.persona_home import DcaSchedule, RebalanceBand, Reflexes

REFLEX_NAMES: tuple[str, ...] = ("stop_loss", "take_profit", "rebalance_sell", "rebalance_buy", "dca")
SCHEDULE_NAMES: tuple[str, ...] = ("dca",)


class ReflexFill(BaseModel):
    """What a reflex decided for the day, before the ledger applies it."""

    name: str
    decision: PersonaDecision


def reflexes_from_traits(traits: dict) -> Optional[Reflexes]:
    """The yaml ``reflexes`` block as stored in ``Persona.traits`` (None when unset)."""
    block = traits.get("reflexes")
    if not block:
        return None
    reflexes = Reflexes.model_validate(block)
    return None if reflexes.is_empty() else reflexes


def effective_reflexes(traits: dict, state: PersonaState) -> Optional[Reflexes]:
    """The yaml defaults with the person's own standing orders laid over them: a stop
    or a target the person asked for (stage 3) replaces the yaml one."""
    base = reflexes_from_traits(traits)
    if not state.standing_orders:
        return base
    merged = base.model_copy() if base is not None else Reflexes()
    for order in state.standing_orders:
        if order.kind == "stop":
            merged = merged.model_copy(update={"stop_loss_pct": abs(order.pct), "stop_sell_pct": order.sell_pct})
        elif order.kind == "target":
            merged = merged.model_copy(update={"take_profit_pct": abs(order.pct), "take_profit_sell_pct": order.sell_pct})
    return None if merged.is_empty() else merged


def btc_weight(state: PersonaState, price: float) -> Optional[float]:
    """BTC value as a share of equity; None when the person has no equity."""
    equity = state.cash_usd + state.btc_units * price
    if equity <= 0:
        return None
    return state.btc_units * price / equity


def _sell(name: str, pct: float, journal: str) -> ReflexFill:
    return ReflexFill(name=name, decision=PersonaDecision(
        trigger=name, action=OrderSide.SELL, size_pct=round(min(100.0, max(0.0, pct)), 4),
        confidence=1.0, journal=journal, order_source="schedule" if name in SCHEDULE_NAMES else "reflex",
    ))


def _buy(name: str, pct: float, journal: str) -> ReflexFill:
    return ReflexFill(name=name, decision=PersonaDecision(
        trigger=name, action=OrderSide.BUY, size_pct=round(min(100.0, max(0.0, pct)), 4),
        confidence=1.0, journal=journal, order_source="schedule" if name in SCHEDULE_NAMES else "reflex",
    ))


def rebalance_fill(band: RebalanceBand, state: PersonaState, price: float) -> Optional[ReflexFill]:
    weight = btc_weight(state, price)
    if weight is None:
        return None
    equity = state.cash_usd + state.btc_units * price
    if weight > band.target_btc_weight + band.band and state.btc_units > 0:
        excess_usd = (weight - band.target_btc_weight) * equity
        pct = excess_usd / (state.btc_units * price) * 100.0
        if excess_usd >= MIN_ORDER_USD:
            return _sell("rebalance_sell", pct,
                         f"My coins reached {weight:.0%} of my money against a {band.target_btc_weight:.0%} target; "
                         f"I sold back to the target as planned.")
    if weight < band.target_btc_weight - band.band and state.cash_usd > 0:
        shortfall_usd = (band.target_btc_weight - weight) * equity
        pct = shortfall_usd / state.cash_usd * 100.0
        if shortfall_usd >= MIN_ORDER_USD:
            return _buy("rebalance_buy", pct,
                        f"My coins fell to {weight:.0%} of my money against a {band.target_btc_weight:.0%} target; "
                        f"I bought back to the target as planned.")
    return None


def dca_fill(dca: DcaSchedule, state: PersonaState, day: date) -> Optional[ReflexFill]:
    if day.weekday() != dca.weekday or state.cash_usd <= 0:
        return None
    pct = dca.pct_cash if dca.pct_cash is not None else (dca.usd or 0.0) / state.cash_usd * 100.0
    pct = min(100.0, pct)                      # a fixed amount above the cash left spends the cash
    amount = state.cash_usd * pct / 100.0
    if amount < MIN_ORDER_USD:
        return None
    return _buy("dca", pct, f"Scheduled buy: ${amount:,.0f} as every week, whatever the price did today.")


def rearm_reflexes(state: PersonaState, reflexes: Optional[Reflexes]) -> PersonaState:
    """An exit that fired re-arms once unrealized P&L has crossed back over its level
    (or the position is gone). Until then it stays quiet, so a 40% target does not sell
    40% of the remainder every day the position is still up."""
    if not state.disarmed_reflexes:
        return state
    pnl = state.unrealized_pnl_pct
    armed = list(state.disarmed_reflexes)
    if "stop_loss" in armed and (reflexes is None or reflexes.stop_loss_pct is None or pnl is None or pnl > -reflexes.stop_loss_pct):
        armed.remove("stop_loss")
    if "take_profit" in armed and (reflexes is None or reflexes.take_profit_pct is None or pnl is None or pnl < reflexes.take_profit_pct):
        armed.remove("take_profit")
    return state if armed == state.disarmed_reflexes else state.model_copy(update={"disarmed_reflexes": armed})


def disarm_reflex(state: PersonaState, name: str) -> PersonaState:
    """Mark an exit as fired; ``rearm_reflexes`` lifts it when P&L crosses back."""
    if name not in ("stop_loss", "take_profit") or name in state.disarmed_reflexes:
        return state
    return state.model_copy(update={"disarmed_reflexes": state.disarmed_reflexes + [name]})


def evaluate_reflexes(
    reflexes: Optional[Reflexes], state: PersonaState, price: float, day: date
) -> Optional[ReflexFill]:
    """The day's reflex order, or None when nothing applies. Priority: stop, target,
    rebalance, DCA. Only one fires: the one-order rule. A disarmed exit is skipped."""
    if reflexes is None:
        return None
    pnl = state.unrealized_pnl_pct
    held = state.btc_units > 0 and state.btc_units * price >= MIN_ORDER_USD
    disarmed = set(state.disarmed_reflexes)
    if (held and pnl is not None and reflexes.stop_loss_pct is not None and pnl <= -reflexes.stop_loss_pct
            and "stop_loss" not in disarmed):
        return _sell("stop_loss", reflexes.stop_sell_pct,
                     f"My stop at -{reflexes.stop_loss_pct:g}% fired: I am {pnl:+.1f}% and sold "
                     f"{reflexes.stop_sell_pct:g}% of my coins without thinking about it.")
    if (held and pnl is not None and reflexes.take_profit_pct is not None and pnl >= reflexes.take_profit_pct
            and "take_profit" not in disarmed):
        return _sell("take_profit", reflexes.take_profit_sell_pct,
                     f"My target at +{reflexes.take_profit_pct:g}% was hit: I am {pnl:+.1f}% and banked "
                     f"{reflexes.take_profit_sell_pct:g}% of my coins as planned.")
    if reflexes.rebalance is not None:
        fill = rebalance_fill(reflexes.rebalance, state, price)
        if fill is not None:
            return fill
    if reflexes.dca is not None:
        fill = dca_fill(reflexes.dca, state, day)
        if fill is not None:
            return fill
    return None


def standing_orders_block(reflexes: Optional[Reflexes]) -> Optional[dict]:
    """What the prompt tells the person about their own standing orders (nullable)."""
    if reflexes is None:
        return None
    block: dict = {}
    if reflexes.stop_loss_pct is not None:
        block["stop"] = {"at_pnl_pct": -reflexes.stop_loss_pct, "sells_pct_of_holdings": reflexes.stop_sell_pct}
    if reflexes.take_profit_pct is not None:
        block["target"] = {"at_pnl_pct": reflexes.take_profit_pct, "sells_pct_of_holdings": reflexes.take_profit_sell_pct}
    if reflexes.rebalance is not None:
        block["rebalance"] = {"target_btc_weight": reflexes.rebalance.target_btc_weight, "band": reflexes.rebalance.band}
    if reflexes.dca is not None:
        block["dca"] = reflexes.dca.model_dump(mode="json", exclude_none=True)
    return block or None


def apply_standing_orders(state: PersonaState, orders: list[StandingOrder]) -> PersonaState:
    """Replace the person's own stop / target with what they asked for today (stage 3)."""
    if not orders:
        return state
    kept = [o for o in state.standing_orders if o.kind not in {n.kind for n in orders}]
    return state.model_copy(update={"standing_orders": kept + list(orders)})


__all__ = [
    "REFLEX_NAMES",
    "SCHEDULE_NAMES",
    "ReflexFill",
    "apply_standing_orders",
    "btc_weight",
    "dca_fill",
    "disarm_reflex",
    "effective_reflexes",
    "evaluate_reflexes",
    "rearm_reflexes",
    "rebalance_fill",
    "reflexes_from_traits",
    "standing_orders_block",
]
