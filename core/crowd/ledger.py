"""The persona ledger: wallets are arithmetic, never a model output.

Order of operations for one persona on day D at close ``C_D``:

1. ``mark_to_market(prev_state_after, C_D, ...)`` -> ``state_before``: the wallet the
   person wakes up with, valued at today's close, with unrealized P&L, drawdown,
   streak, regret and mood refreshed.
2. The model reads ``state_before`` (with everything else) and returns a decision.
3. ``apply_order(state_before, decision, C_D, spec, ...)`` -> ``(state_after, order)``:
   the decision becomes an order at today's close, capped by the archetype spec,
   with a fee; money is conserved.

Simplifications, all disclosed: orders fill at the daily close; no leverage
liquidation mechanics (leverage is a trait the prompt reads, not a margin engine);
one fee rate for everyone.
"""
from __future__ import annotations

from datetime import date

from core.crowd.models import (
    ArchetypeSpec,
    OrderSide,
    Persona,
    PersonaDecision,
    PersonaOrder,
    PersonaState,
)

DEFAULT_FEE_BPS = 10.0          # 0.10% taker fee on notional
MIN_ORDER_USD = 5.0             # below this an order is a HOLD, not a trade
REGRET_LOOKBACK_DAYS = 5
REGRET_THRESHOLD_PCT = 3.0      # price up this much since a sale = regret
MAX_JOURNAL = 5
MAX_LAST_ACTIONS = 3


def initial_state(persona: Persona, price: float) -> PersonaState:
    """Day-zero wallet: ``initial_btc_fraction`` of the money already in BTC at ``price``.

    The entry is today's price, so the person starts flat on P&L — a methodical
    holder "already in" is a position, not a windfall.
    """
    if price <= 0:
        raise ValueError("price must be positive")
    invested = persona.initial_cash_usd * persona.initial_btc_fraction
    btc = invested / price
    cash = persona.initial_cash_usd - invested
    equity = cash + btc * price
    return PersonaState(
        cash_usd=round(cash, 2),
        btc_units=btc,
        avg_entry=price if btc > 0 else None,
        unrealized_pnl_pct=0.0 if btc > 0 else None,
        realized_pnl_usd=0.0,
        equity_usd=round(equity, 2),
        peak_equity_usd=round(equity, 2),
        drawdown_pct=0.0,
        days_in_position=0,
        losing_streak=0,
        regret_flag=False,
        mood="neutral",
    )


def personal_spec(spec: ArchetypeSpec, traits: dict) -> ArchetypeSpec:
    """The archetype cap, tightened by the person's own ``max_buy_pct`` when set (plan 018).

    A person's threshold can only lower the archetype cap, never raise it.
    """
    own = traits.get("max_buy_pct")
    if own is None or float(own) >= spec.max_buy_pct_cash:
        return spec
    return spec.model_copy(update={"max_buy_pct_cash": max(0.0, float(own))})


def order_capacity(state: PersonaState, spec: ArchetypeSpec, price: float) -> tuple[bool, bool]:
    """``(can_buy, can_sell)``: whether an order at the person's cap would clear
    ``MIN_ORDER_USD``. A FOMO trader with $4 left can decide BUY but cannot buy;
    this says so before anyone asks (plan 019 stage 0)."""
    if price <= 0:
        raise ValueError("price must be positive")
    can_buy = state.cash_usd * spec.max_buy_pct_cash / 100.0 >= MIN_ORDER_USD
    can_sell = state.btc_units * price * spec.max_sell_pct_holdings / 100.0 >= MIN_ORDER_USD
    return can_buy, can_sell


def _mood(state: PersonaState) -> str:
    """A label the prompt can read. Derived, never asked for."""
    pnl = state.unrealized_pnl_pct
    if state.losing_streak >= 3 or state.drawdown_pct <= -12:
        return "burned"
    if state.regret_flag:
        return "regretful"
    if pnl is not None and pnl >= 10:
        return "euphoric"
    if pnl is not None and pnl >= 3:
        return "confident"
    if pnl is not None and pnl <= -5:
        return "anxious"
    if state.losing_streak >= 2:
        return "anxious"
    return "neutral"


def mark_to_market(
    state: PersonaState,
    price: float,
    today: date,
) -> PersonaState:
    """Value yesterday's wallet at today's close and refresh the derived fields.

    ``losing_streak`` counts consecutive marks where equity fell while the person
    held BTC. ``regret_flag`` is set when the person sold within the last
    ``REGRET_LOOKBACK_DAYS`` and price has since risen ``REGRET_THRESHOLD_PCT``.
    """
    if price <= 0:
        raise ValueError("price must be positive")
    equity = state.cash_usd + state.btc_units * price
    held = state.btc_units > 0

    unrealized = None
    if held and state.avg_entry:
        unrealized = (price - state.avg_entry) / state.avg_entry * 100

    fell = held and equity < state.equity_usd - 1e-9
    losing_streak = state.losing_streak + 1 if fell else (0 if held else state.losing_streak)
    if not held:
        losing_streak = 0

    peak = max(state.peak_equity_usd, equity)
    drawdown = (equity - peak) / peak * 100 if peak > 0 else 0.0

    regret = False
    if state.last_sale_price and state.last_sale_date:
        recent = (today - state.last_sale_date).days <= REGRET_LOOKBACK_DAYS
        up = (price - state.last_sale_price) / state.last_sale_price * 100
        regret = recent and up >= REGRET_THRESHOLD_PCT

    new = state.model_copy(
        update={
            "unrealized_pnl_pct": round(unrealized, 4) if unrealized is not None else None,
            "equity_usd": round(equity, 2),
            "peak_equity_usd": round(peak, 2),
            "drawdown_pct": round(drawdown, 4),
            "days_in_position": state.days_in_position + 1 if held else 0,
            "losing_streak": losing_streak,
            "regret_flag": regret,
        }
    )
    return new.model_copy(update={"mood": _mood(new)})


def apply_order(
    state: PersonaState,
    decision: PersonaDecision,
    price: float,
    spec: ArchetypeSpec,
    today: date,
    fee_bps: float = DEFAULT_FEE_BPS,
) -> tuple[PersonaState, PersonaOrder]:
    """Turn a decision into an executed order and the wallet after it.

    Caps come from the archetype spec, not the model. A BUY spends ``size_pct`` of
    cash; a SELL disposes of ``size_pct`` of holdings. Fees reduce cash. Realized
    P&L on a sale is measured against the average entry. Money is conserved:
    cash + btc*price before == cash + btc*price after + fee.
    """
    if price <= 0:
        raise ValueError("price must be positive")
    side = decision.action
    requested = float(decision.size_pct)
    fee_rate = fee_bps / 10_000.0

    if side == OrderSide.BUY:
        executed = min(requested, spec.max_buy_pct_cash)
        usd = state.cash_usd * executed / 100.0
        if usd < MIN_ORDER_USD or state.cash_usd <= 0:
            return _hold(state, decision, price, today, requested), PersonaOrder(
                side=OrderSide.HOLD, price=price, requested_pct=requested, executed_pct=0.0
            )
        fee = usd * fee_rate
        btc = (usd - fee) / price
        new_btc = state.btc_units + btc
        # Volume-weighted average entry across the old position and the new lot.
        prev_cost = (state.avg_entry or 0.0) * state.btc_units
        avg_entry = (prev_cost + btc * price) / new_btc if new_btc > 0 else None
        new = state.model_copy(
            update={
                "cash_usd": round(state.cash_usd - usd, 2),
                "btc_units": new_btc,
                "avg_entry": avg_entry,
                "last_actions": _push(state.last_actions, "BUY", MAX_LAST_ACTIONS),
                "journal": _push(state.journal, decision.journal, MAX_JOURNAL),
                "days_since_trade": 0,
            }
        )
        new = _revalue(new, price)
        order = PersonaOrder(
            side=OrderSide.BUY, usd=round(usd, 2), btc=btc, price=price,
            requested_pct=requested, executed_pct=executed,
            capped=executed < requested, fee_usd=round(fee, 4),
        )
        return new, order

    if side == OrderSide.SELL:
        executed = min(requested, spec.max_sell_pct_holdings)
        btc = state.btc_units * executed / 100.0
        usd = btc * price
        if usd < MIN_ORDER_USD or state.btc_units <= 0:
            return _hold(state, decision, price, today, requested), PersonaOrder(
                side=OrderSide.HOLD, price=price, requested_pct=requested, executed_pct=0.0
            )
        fee = usd * fee_rate
        realized = (price - (state.avg_entry or price)) * btc
        remaining = state.btc_units - btc
        new = state.model_copy(
            update={
                "cash_usd": round(state.cash_usd + usd - fee, 2),
                "btc_units": remaining if remaining > 1e-12 else 0.0,
                "avg_entry": state.avg_entry if remaining > 1e-12 else None,
                "realized_pnl_usd": round(state.realized_pnl_usd + realized, 2),
                "last_sale_price": price,
                "last_sale_date": today,
                "last_actions": _push(state.last_actions, "SELL", MAX_LAST_ACTIONS),
                "journal": _push(state.journal, decision.journal, MAX_JOURNAL),
                "days_since_trade": 0,
            }
        )
        if new.btc_units == 0.0:
            new = new.model_copy(update={"days_in_position": 0, "losing_streak": 0})
        new = _revalue(new, price)
        order = PersonaOrder(
            side=OrderSide.SELL, usd=round(-usd, 2), btc=-btc, price=price,
            requested_pct=requested, executed_pct=executed,
            capped=executed < requested, fee_usd=round(fee, 4),
        )
        return new, order

    return _hold(state, decision, price, today, requested), PersonaOrder(
        side=OrderSide.HOLD, price=price, requested_pct=requested, executed_pct=0.0
    )


def _hold(
    state: PersonaState, decision: PersonaDecision, price: float, today: date, requested: float
) -> PersonaState:
    new = state.model_copy(
        update={
            "last_actions": _push(state.last_actions, "HOLD", MAX_LAST_ACTIONS),
            "journal": _push(state.journal, decision.journal, MAX_JOURNAL),
            "days_since_trade": state.days_since_trade + 1,
        }
    )
    return _revalue(new, price)


def _revalue(state: PersonaState, price: float) -> PersonaState:
    equity = state.cash_usd + state.btc_units * price
    unrealized = None
    if state.btc_units > 0 and state.avg_entry:
        unrealized = round((price - state.avg_entry) / state.avg_entry * 100, 4)
    peak = max(state.peak_equity_usd, equity)
    new = state.model_copy(
        update={
            "equity_usd": round(equity, 2),
            "unrealized_pnl_pct": unrealized,
            "peak_equity_usd": round(peak, 2),
            "drawdown_pct": round((equity - peak) / peak * 100, 4) if peak > 0 else 0.0,
        }
    )
    return new.model_copy(update={"mood": _mood(new)})


def _push(items: list[str], value: str, limit: int) -> list[str]:
    text = (value or "").strip()
    if not text:
        return list(items)[-limit:]
    return (list(items) + [text])[-limit:]


__all__ = [
    "DEFAULT_FEE_BPS",
    "MIN_ORDER_USD",
    "apply_order",
    "initial_state",
    "mark_to_market",
    "order_capacity",
    "personal_spec",
]
