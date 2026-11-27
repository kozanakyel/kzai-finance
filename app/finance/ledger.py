"""The ledger: wallets are arithmetic, never a model output.

Order of operations for one wallet on day D at close ``C_D``:

1. ``mark_to_market(prev_state_after, C_D, ...)`` -> ``state_before``: the wallet its
   holder wakes up with, valued at today's close, with unrealized P&L, drawdown,
   streak, regret and mood refreshed.
2. The holder reads ``state_before`` and returns an ``OrderIntent``.
3. ``apply_order(state_before, intent, C_D, limits, ...)`` -> ``(state_after, order)``:
   the intent becomes an order at today's close, capped by the trading limits,
   with a fee; money is conserved.

Simplifications, all disclosed: orders fill at the daily close; no leverage
liquidation mechanics (leverage is a trait the prompt reads, not a margin engine);
one fee rate for everyone.
"""
from __future__ import annotations

from datetime import date

from app.finance.models import Order, OrderIntent, OrderSide, TradingLimits, WalletState

DEFAULT_FEE_BPS = 10.0          # 0.10% taker fee on notional
MIN_ORDER_USD = 5.0             # below this an order is a HOLD, not a trade
DUST_SHARE = 0.02               # a sale that would leave less than this share of equity in coins sells them all
REGRET_LOOKBACK_DAYS = 5
REGRET_THRESHOLD_PCT = 3.0      # price up this much since a sale = regret
MAX_JOURNAL = 5
MAX_LAST_ACTIONS = 3


def open_wallet(initial_cash_usd: float, initial_asset_fraction: float, price: float) -> WalletState:
    """Day-zero wallet: ``initial_asset_fraction`` of the money already in the asset at ``price``.

    The entry is today's price, so the holder starts flat on P&L: someone "already in"
    holds a position, not a windfall.
    """
    if price <= 0:
        raise ValueError("price must be positive")
    invested = initial_cash_usd * initial_asset_fraction
    units = invested / price
    cash = initial_cash_usd - invested
    equity = cash + units * price
    return WalletState(
        cash_usd=round(cash, 2),
        units=units,
        avg_entry=price if units > 0 else None,
        unrealized_pnl_pct=0.0 if units > 0 else None,
        realized_pnl_usd=0.0,
        equity_usd=round(equity, 2),
        peak_equity_usd=round(equity, 2),
        drawdown_pct=0.0,
        days_in_position=0,
        losing_streak=0,
        regret_flag=False,
        mood="neutral",
    )


def personal_limits(spec: TradingLimits, traits: dict) -> TradingLimits:
    """The archetype cap, tightened by the person's own ``max_buy_pct`` when set.

    A person's threshold can only lower the archetype cap, never raise it.
    """
    own = traits.get("max_buy_pct")
    if own is None or float(own) >= spec.max_buy_pct_cash:
        return spec
    return spec.model_copy(update={"max_buy_pct_cash": max(0.0, float(own))})


def order_capacity(state: WalletState, spec: TradingLimits, price: float) -> tuple[bool, bool]:
    """``(can_buy, can_sell)``: whether an order at the person's cap would clear
    ``MIN_ORDER_USD``. A FOMO trader with $4 left can decide BUY but cannot buy;
    this says so before anyone asks."""
    if price <= 0:
        raise ValueError("price must be positive")
    can_buy = state.cash_usd * spec.max_buy_pct_cash / 100.0 >= MIN_ORDER_USD
    can_sell = state.units * price * spec.max_sell_pct_holdings / 100.0 >= MIN_ORDER_USD
    return can_buy, can_sell


def _mood(state: WalletState) -> str:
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
    state: WalletState,
    price: float,
    today: date,
) -> WalletState:
    """Value yesterday's wallet at today's close and refresh the derived fields.

    ``losing_streak`` counts consecutive marks where equity fell while the person
    held coins. ``regret_flag`` is set when the person sold within the last
    ``REGRET_LOOKBACK_DAYS`` and price has since risen ``REGRET_THRESHOLD_PCT``.
    """
    if price <= 0:
        raise ValueError("price must be positive")
    equity = state.cash_usd + state.units * price
    held = state.units > 0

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
            "days_under_water": (
                ((state.days_under_water if state.days_under_water is not None else state.days_in_position) + 1)
                if unrealized is not None and unrealized < 0 else 0
            ),
            "losing_streak": losing_streak,
            "regret_flag": regret,
        }
    )
    return new.model_copy(update={"mood": _mood(new)})


def apply_order(
    state: WalletState,
    decision: OrderIntent,
    price: float,
    spec: TradingLimits,
    today: date,
    fee_bps: float = DEFAULT_FEE_BPS,
) -> tuple[WalletState, Order]:
    """Turn a decision into an executed order and the wallet after it.

    Caps come from the archetype spec, not the model. A BUY spends ``size_pct`` of
    cash; a SELL disposes of ``size_pct`` of holdings. Fees reduce cash. Realized
    P&L on a sale is measured against the average entry. Money is conserved:
    cash + units*price before == cash + units*price after + fee.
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
            return _hold(state, decision, price, today, requested), Order(
                side=OrderSide.HOLD, price=price, requested_pct=requested, executed_pct=0.0
            )
        fee = usd * fee_rate
        units = (usd - fee) / price
        new_units = state.units + units
        # Volume-weighted average entry across the old position and the new lot.
        prev_cost = (state.avg_entry or 0.0) * state.units
        avg_entry = (prev_cost + units * price) / new_units if new_units > 0 else None
        new = state.model_copy(
            update={
                "cash_usd": round(state.cash_usd - usd, 2),
                "units": new_units,
                "avg_entry": avg_entry,
                "last_actions": _push(state.last_actions, "BUY", MAX_LAST_ACTIONS),
                "journal": _push(state.journal, decision.journal, MAX_JOURNAL),
                "days_since_trade": 0,
            }
        )
        new = _revalue(new, price)
        order = Order(
            side=OrderSide.BUY, usd=round(usd, 2), units=units, price=price,
            requested_pct=requested, executed_pct=executed,
            capped=executed < requested, fee_usd=round(fee, 4),
        )
        return new, order

    if side == OrderSide.SELL:
        executed = min(requested, spec.max_sell_pct_holdings)
        # Dust: what would be left is too small to be a position (METH-07 sold a tenth of a
        # tenth for weeks). The sale takes it all, past the cap: the cap is about size.
        equity_now = state.cash_usd + state.units * price
        left_usd = state.units * (1 - executed / 100.0) * price
        if executed < 100.0 and equity_now > 0 and left_usd < DUST_SHARE * equity_now:
            executed = 100.0
        units = state.units * executed / 100.0
        usd = units * price
        if usd < MIN_ORDER_USD or state.units <= 0:
            return _hold(state, decision, price, today, requested), Order(
                side=OrderSide.HOLD, price=price, requested_pct=requested, executed_pct=0.0
            )
        fee = usd * fee_rate
        realized = (price - (state.avg_entry or price)) * units
        remaining = state.units - units
        new = state.model_copy(
            update={
                "cash_usd": round(state.cash_usd + usd - fee, 2),
                "units": remaining if remaining > 1e-12 else 0.0,
                "avg_entry": state.avg_entry if remaining > 1e-12 else None,
                "realized_pnl_usd": round(state.realized_pnl_usd + realized, 2),
                "last_sale_price": price,
                "last_sale_date": today,
                "last_actions": _push(state.last_actions, "SELL", MAX_LAST_ACTIONS),
                "journal": _push(state.journal, decision.journal, MAX_JOURNAL),
                "days_since_trade": 0,
            }
        )
        if new.units == 0.0:
            new = new.model_copy(update={"days_in_position": 0, "losing_streak": 0})
        new = _revalue(new, price)
        order = Order(
            side=OrderSide.SELL, usd=round(-usd, 2), units=-units, price=price,
            requested_pct=requested, executed_pct=executed,
            capped=executed < requested, fee_usd=round(fee, 4),
        )
        return new, order

    return _hold(state, decision, price, today, requested), Order(
        side=OrderSide.HOLD, price=price, requested_pct=requested, executed_pct=0.0
    )


def _hold(
    state: WalletState, decision: OrderIntent, price: float, today: date, requested: float
) -> WalletState:
    new = state.model_copy(
        update={
            "last_actions": _push(state.last_actions, "HOLD", MAX_LAST_ACTIONS),
            "journal": _push(state.journal, decision.journal, MAX_JOURNAL),
            "days_since_trade": state.days_since_trade + 1,
        }
    )
    return _revalue(new, price)


def _revalue(state: WalletState, price: float) -> WalletState:
    equity = state.cash_usd + state.units * price
    unrealized = None
    if state.units > 0 and state.avg_entry:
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
    "DUST_SHARE",
    "MIN_ORDER_USD",
    "apply_order",
    "open_wallet",
    "mark_to_market",
    "order_capacity",
    "personal_limits",
]
