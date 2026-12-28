"""Reflexes: standing orders and schedules that run before anyone is asked.

Four mechanisms, all arithmetic, all from the person's own numbers:

* **stop**: unrealized P&L at or below ``-stop_loss_pct`` sells ``stop_sell_pct`` of holdings.
* **target**: unrealized P&L at or above ``take_profit_pct`` sells ``take_profit_sell_pct``.
  No red day required — the all-HOLD diagnosis of 2026-09-30 (FOMO up 3–5% with $6 cash).
* **rebalance**: the asset's weight of equity left ``target ± band`` -> trade back to the target.
* **dip buy**: the price stands ``every_pct`` under the average entry, or under the last tranche
  once one filled -> buy ``buy_pct_cash``.
* **dca**: on the scheduled weekday, buy a fixed share of cash (or a fixed amount).

A stop that fired and is still disarmed is the person's own decision to be out: until P&L has
climbed back over the stop level, neither the band nor a dip tranche buys the coins back (the
stop-sell, band-buy loop of CAUT-01..03 in November 2026).

One order per person per day (plan decision): the first mechanism that applies, in the
order above, is the day's order; the model is not asked for one that day and the person reads
an automatic journal line tomorrow. Nothing here calls a model or does I/O.
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Optional

from pydantic import BaseModel

from app.finance.ledger import MIN_ORDER_USD
from app.finance.models import OrderIntent, OrderSide, StandingOrder, WalletState
from app.finance.rules import DcaSchedule, DipBuy, HolderCycle, RebalanceBand, Reflexes

REFLEX_NAMES: tuple[str, ...] = ("stop_loss", "take_profit", "rebalance_sell", "rebalance_buy", "dip_buy", "dca")
SCHEDULE_NAMES: tuple[str, ...] = ("dca",)


class ReflexFill(BaseModel):
    """What a reflex decided for the day, before the ledger applies it."""

    name: str
    decision: OrderIntent


def reflexes_from_traits(traits: dict) -> Optional[Reflexes]:
    """The ``reflexes`` block of a holder's traits (None when unset)."""
    block = traits.get("reflexes")
    if not block:
        return None
    reflexes = Reflexes.model_validate(block)
    return None if reflexes.is_empty() else reflexes


def effective_reflexes(traits: dict, state: WalletState) -> Optional[Reflexes]:
    """The yaml defaults with the person's own standing orders laid over them: a stop
    or a target the person asked for replaces the yaml one."""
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


def asset_weight(state: WalletState, price: float) -> Optional[float]:
    """The holding's value as a share of equity; None when there is no equity."""
    equity = state.cash_usd + state.units * price
    if equity <= 0:
        return None
    return state.units * price / equity


def _sell(name: str, pct: float, journal: str) -> ReflexFill:
    return ReflexFill(name=name, decision=OrderIntent(
        trigger=name, action=OrderSide.SELL, size_pct=round(min(100.0, max(0.0, pct)), 4),
        confidence=1.0, journal=journal, order_source="schedule" if name in SCHEDULE_NAMES else "reflex",
    ))


def _buy(name: str, pct: float, journal: str) -> ReflexFill:
    return ReflexFill(name=name, decision=OrderIntent(
        trigger=name, action=OrderSide.BUY, size_pct=round(min(100.0, max(0.0, pct)), 4),
        confidence=1.0, journal=journal, order_source="schedule" if name in SCHEDULE_NAMES else "reflex",
    ))


def rebalance_fill(band: RebalanceBand, state: WalletState, price: float,
                   buy_allowed: bool = True) -> Optional[ReflexFill]:
    weight = asset_weight(state, price)
    if weight is None:
        return None
    equity = state.cash_usd + state.units * price
    if weight > band.target_asset_weight + band.band and state.units > 0:
        excess_usd = (weight - band.target_asset_weight) * equity
        pct = excess_usd / (state.units * price) * 100.0
        if excess_usd >= MIN_ORDER_USD:
            return _sell("rebalance_sell", pct,
                         f"My coins reached {weight:.0%} of my money against a {band.target_asset_weight:.0%} target; "
                         f"I sold back to the target as planned.")
    if buy_allowed and weight < band.target_asset_weight - band.band and state.cash_usd > 0:
        shortfall_usd = (band.target_asset_weight - weight) * equity
        pct = shortfall_usd / state.cash_usd * 100.0
        if shortfall_usd >= MIN_ORDER_USD:
            return _buy("rebalance_buy", pct,
                        f"My coins fell to {weight:.0%} of my money against a {band.target_asset_weight:.0%} target; "
                        f"I bought back to the target as planned.")
    return None


def dip_reference(state: WalletState) -> Optional[float]:
    """The price a dip step is measured from: the last tranche, else the average entry."""
    return state.last_dip_price or state.avg_entry


def dip_fill(dip: DipBuy, state: WalletState, price: float) -> Optional[ReflexFill]:
    reference = dip_reference(state)
    if state.units <= 0 or not reference or state.cash_usd <= 0:
        return None
    under = (price - reference) / reference * 100
    amount = state.cash_usd * dip.buy_pct_cash / 100.0
    if under > -dip.every_pct or amount < MIN_ORDER_USD:
        return None
    since = "my last tranche" if state.last_dip_price else "my average"
    return _buy("dip_buy", dip.buy_pct_cash,
                f"The price is {under:+.1f}% against {since}, past my {dip.every_pct:g}% step: "
                f"I bought a tranche of {dip.buy_pct_cash:g}% of my cash, as planned.")


def holder_cycle_fill(
    hc: HolderCycle, state: WalletState, price: float, day: date, recent_closes: Optional[list[float]]
) -> Optional[ReflexFill]:
    """A slice into a rally while in profit, or a slice given up on a sharp down day after a long
    time under water; nothing in between. ``recent_closes`` are the closes before today, oldest first."""
    pnl = state.unrealized_pnl_pct
    if pnl is None or state.units * price < MIN_ORDER_USD or not recent_closes:
        return None
    if state.last_sale_date is not None and (day - state.last_sale_date).days < hc.cooldown_days:
        return None
    low = min(recent_closes[-30:])
    rise = (price / low - 1.0) * 100.0 if low > 0 else 0.0
    if pnl >= hc.rally_profit_pct and rise >= hc.rally_rise_pct:
        return _sell("holder_rally", hc.rally_sell_pct,
                     f"I am {pnl:+.1f}% on my coins and the price is {rise:+.1f}% off its 30-day low: "
                     f"I sold {hc.rally_sell_pct:g}% into the rally, the way I always have.")
    drop = (price / recent_closes[-1] - 1.0) * 100.0 if recent_closes[-1] > 0 else 0.0
    under = state.days_under_water or 0
    if under >= hc.give_up_days and pnl <= -hc.give_up_loss_pct and drop <= -hc.give_up_drop_pct:
        return _sell("holder_give_up", hc.give_up_sell_pct,
                     f"{under} days under water, {pnl:+.1f}% on my coins, and {drop:+.1f}% today: "
                     f"I gave up {hc.give_up_sell_pct:g}% of my coins.")
    return None


def dca_fill(dca: DcaSchedule, state: WalletState, day: date) -> Optional[ReflexFill]:
    if day.weekday() != dca.weekday or state.cash_usd <= 0:
        return None
    pct = dca.pct_cash if dca.pct_cash is not None else (dca.usd or 0.0) / state.cash_usd * 100.0
    pct = min(100.0, pct)                      # a fixed amount above the cash left spends the cash
    amount = state.cash_usd * pct / 100.0
    if amount < MIN_ORDER_USD:
        return None
    return _buy("dca", pct, f"Scheduled buy: ${amount:,.0f} as every week, whatever the price did today.")


def rearm_reflexes(state: WalletState, reflexes: Optional[Reflexes]) -> WalletState:
    """An exit that fired re-arms once unrealized P&L has crossed back over its level
    (or the position is gone). Until then it stays quiet, so a 40% target does not sell
    40% of the remainder every day the position is still up. Dip steps start over once the
    price is back over the average entry."""
    if state.last_dip_price is not None and (state.unrealized_pnl_pct is None or state.unrealized_pnl_pct >= 0):
        state = state.model_copy(update={"last_dip_price": None})
    if not state.disarmed_reflexes:
        return state
    pnl = state.unrealized_pnl_pct
    armed = list(state.disarmed_reflexes)
    if "stop_loss" in armed and (reflexes is None or reflexes.stop_loss_pct is None or pnl is None or pnl > -reflexes.stop_loss_pct):
        armed.remove("stop_loss")
    if "take_profit" in armed and (reflexes is None or reflexes.take_profit_pct is None or pnl is None or pnl < reflexes.take_profit_pct):
        armed.remove("take_profit")
    return state if armed == state.disarmed_reflexes else state.model_copy(update={"disarmed_reflexes": armed})


def disarm_reflex(state: WalletState, name: str, price: Optional[float] = None) -> WalletState:
    """Mark an exit as fired; ``rearm_reflexes`` lifts it when P&L crosses back. A dip
    tranche keeps its price, so the next step is measured from it."""
    if name == "dip_buy" and price:
        return state.model_copy(update={"last_dip_price": float(price)})
    if name not in ("stop_loss", "take_profit") or name in state.disarmed_reflexes:
        return state
    return state.model_copy(update={"disarmed_reflexes": state.disarmed_reflexes + [name]})


def evaluate_reflexes(
    reflexes: Optional[Reflexes], state: WalletState, price: float, day: date,
    recent_closes: Optional[list[float]] = None,
) -> Optional[ReflexFill]:
    """The day's reflex order, or None when nothing applies. Priority: stop, target, holder
    cycle, rebalance, dip, DCA. Only one fires: the one-order rule. A disarmed exit is skipped."""
    if reflexes is None:
        return None
    pnl = state.unrealized_pnl_pct
    held = state.units > 0 and state.units * price >= MIN_ORDER_USD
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
    if reflexes.holder_cycle is not None:
        fill = holder_cycle_fill(reflexes.holder_cycle, state, price, day, recent_closes)
        if fill is not None:
            return fill
    stopped_out = "stop_loss" in disarmed
    if reflexes.rebalance is not None:
        fill = rebalance_fill(reflexes.rebalance, state, price, buy_allowed=not stopped_out)
        if fill is not None:
            return fill
    # A dip ladder keeps buying after the holder's own stop fired (2026-11-27, owner): a small holder
    # who was stopped out still buys the fall in steps. The rebalance band above still waits.
    if reflexes.dip_buy is not None:
        fill = dip_fill(reflexes.dip_buy, state, price)
        if fill is not None:
            return fill
    if reflexes.dca is not None:
        fill = dca_fill(reflexes.dca, state, day)
        if fill is not None:
            return fill
    return None


def _off(side: str, level: float) -> str:
    return (f"off: it already fired and sells nothing now; it switches on again once my unrealized "
            f"P&L is back {side} {level}%")


def standing_orders_block(reflexes: Optional[Reflexes], disarmed: Sequence[str] = ()) -> Optional[dict]:
    """What the prompt tells the person about their own standing orders (nullable).

    ``disarmed`` names the exits that already fired and stay quiet (``rearm_reflexes``). Those
    carry a ``status`` that says so; an exit without one can fire."""
    if reflexes is None:
        return None
    block: dict = {}
    if reflexes.stop_loss_pct is not None:
        block["stop"] = {"at_pnl_pct": -reflexes.stop_loss_pct, "sells_pct_of_holdings": reflexes.stop_sell_pct}
        if "stop_loss" in disarmed:
            block["stop"]["status"] = _off("above", -reflexes.stop_loss_pct)
    if reflexes.take_profit_pct is not None:
        block["target"] = {"at_pnl_pct": reflexes.take_profit_pct, "sells_pct_of_holdings": reflexes.take_profit_sell_pct}
        if "take_profit" in disarmed:
            block["target"]["status"] = _off("below", reflexes.take_profit_pct)
    if reflexes.rebalance is not None:
        block["rebalance"] = {"target_asset_weight": reflexes.rebalance.target_asset_weight, "band": reflexes.rebalance.band}
    if reflexes.dip_buy is not None:
        block["dip_buy"] = {"each_time_pnl_pct_is": -reflexes.dip_buy.every_pct,
                            "buys_pct_of_cash": reflexes.dip_buy.buy_pct_cash}
    if reflexes.dca is not None:
        block["dca"] = reflexes.dca.model_dump(mode="json", exclude_none=True)
    if reflexes.holder_cycle is not None:
        hc = reflexes.holder_cycle
        block["holder_cycle"] = {
            "in_profit_rally": {"at_pnl_pct_at_least": hc.rally_profit_pct,
                                "price_above_30d_low_pct": hc.rally_rise_pct, "sells_pct_of_holdings": hc.rally_sell_pct},
            "giving_up": {"after_days_under_water": hc.give_up_days, "at_pnl_pct_at_most": -hc.give_up_loss_pct,
                          "on_a_day_down_pct": -hc.give_up_drop_pct, "sells_pct_of_holdings": hc.give_up_sell_pct},
            "under_water_otherwise": "hold",
            "at_most_one_slice_every_days": hc.cooldown_days,
        }
    return block or None


def apply_standing_orders(state: WalletState, orders: list[StandingOrder]) -> WalletState:
    """Replace the person's own stop / target with what they asked for today."""
    if not orders:
        return state
    kept = [o for o in state.standing_orders if o.kind not in {n.kind for n in orders}]
    return state.model_copy(update={"standing_orders": kept + list(orders)})


__all__ = [
    "REFLEX_NAMES",
    "SCHEDULE_NAMES",
    "ReflexFill",
    "apply_standing_orders",
    "asset_weight",
    "dca_fill",
    "dip_fill",
    "dip_reference",
    "disarm_reflex",
    "effective_reflexes",
    "evaluate_reflexes",
    "rearm_reflexes",
    "rebalance_fill",
    "reflexes_from_traits",
    "standing_orders_block",
]
