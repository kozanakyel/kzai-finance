"""The payoff matrix: what the holders' own rules would force at each price shock.

A holder with standing orders is evaluated on exactly those: their stop sells its
share, their target sells its share, their rebalance band trades back to target, all
at the shocked price. A holder without them falls back to their trading limits: a
downward shock past ``loss_tolerance_pct`` forces ``forced_sell_pct`` of holdings, an
upward shock makes a cash holder chase with ``chase_pct``. Judgement is never assumed.
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from app.finance.models import ForcedFlow, TradingLimits, WalletState
from app.finance.reflexes import asset_weight, dip_reference, effective_reflexes

DEFAULT_SHOCKS_PCT = (-5.0, -3.0, 3.0, 5.0)
# The smallest forced flow at a 3% shock, as a share of crowd equity, that names an exposed side.
EXPOSED_SHARE = 0.01


class Holder(BaseModel):
    """One wallet in the matrix: its state, its limits and its standing rules (``traits``)."""

    state: WalletState
    limits: Optional[TradingLimits] = None
    traits: dict = Field(default_factory=dict)


def _own_rules_at_shock(holder: Holder, shocked: float) -> tuple[float, float] | None:
    """``(forced_sell_usd, forced_buy_usd)`` from the holder's own standing orders at the
    shocked price, or None when they have none and the limits apply. Schedules do not
    react to price."""
    state = holder.state
    reflexes = effective_reflexes(holder.traits, state)
    if reflexes is None:
        return None
    sell = buy = 0.0
    held = state.units > 0 and state.avg_entry
    pnl = (shocked - state.avg_entry) / state.avg_entry * 100 if held else None
    # An exit that already fired stays quiet until P&L crosses back over its level
    # (``reflexes.evaluate_reflexes``); the matrix must not count it a second time.
    disarmed = set(state.disarmed_reflexes)
    if (pnl is not None and reflexes.stop_loss_pct is not None and pnl <= -reflexes.stop_loss_pct
            and "stop_loss" not in disarmed):
        sell = state.units * shocked * reflexes.stop_sell_pct / 100.0
    elif (pnl is not None and reflexes.take_profit_pct is not None and pnl >= reflexes.take_profit_pct
            and "take_profit" not in disarmed):
        sell = state.units * shocked * reflexes.take_profit_sell_pct / 100.0
    elif reflexes.rebalance is not None:
        shocked_state = state.model_copy(update={"equity_usd": state.cash_usd + state.units * shocked})
        weight = asset_weight(shocked_state, shocked)
        band = reflexes.rebalance
        if weight is not None:
            equity = shocked_state.equity_usd
            if weight > band.target_asset_weight + band.band:
                sell = (weight - band.target_asset_weight) * equity
            elif weight < band.target_asset_weight - band.band and "stop_loss" not in disarmed:
                buy = min(state.cash_usd, (band.target_asset_weight - weight) * equity)
    reference = dip_reference(state) if held else None
    if (sell == 0 and buy == 0 and reference and reflexes.dip_buy is not None and "stop_loss" not in disarmed
            and (shocked - reference) / reference * 100 <= -reflexes.dip_buy.every_pct):
        buy = state.cash_usd * reflexes.dip_buy.buy_pct_cash / 100.0
    return sell, buy


def forced_flows(
    holders: list[Holder],
    price: float,
    shocks_pct: tuple[float, ...] = DEFAULT_SHOCKS_PCT,
) -> list[ForcedFlow]:
    """One row per shock, from real positions."""
    out: list[ForcedFlow] = []
    for shock in shocks_pct:
        shocked = price * (1 + shock / 100.0)
        sell_usd = 0.0
        buy_usd = 0.0
        n_sell = 0
        n_buy = 0
        for holder in holders:
            limits = holder.limits
            if limits is None:
                continue
            own = _own_rules_at_shock(holder, shocked)
            if own is not None:
                sell, buy = own
                if sell > 0:
                    sell_usd += sell
                    n_sell += 1
                if buy > 0:
                    buy_usd += buy
                    n_buy += 1
                continue
            state = holder.state
            tolerance = float(holder.traits.get("loss_tolerance_pct", 8.0))
            if shock < 0 and state.units > 0 and state.avg_entry:
                pnl_after = (shocked - state.avg_entry) / state.avg_entry * 100
                if pnl_after <= -tolerance and limits.forced_sell_pct > 0:
                    sell_usd += state.units * shocked * limits.forced_sell_pct / 100.0
                    n_sell += 1
            if shock > 0 and state.cash_usd > 0 and limits.chase_pct > 0:
                buy_usd += state.cash_usd * limits.chase_pct / 100.0
                n_buy += 1
        out.append(
            ForcedFlow(
                shock_pct=shock,
                forced_sell_usd=round(sell_usd, 2),
                forced_buy_usd=round(buy_usd, 2),
                n_forced_sellers=n_sell,
                n_forced_buyers=n_buy,
            )
        )
    return out


def trap_side(flows: list[ForcedFlow], crowd_equity_usd: float) -> str:
    """Which side is exposed: more forced selling at -3% than forced buying at +3%
    means the long crowd is the one that gets hunted, and vice versa.

    A side is named only when its forced flow at 3% reaches ``EXPOSED_SHARE`` of the crowd's
    equity. Below that line nothing is exposed and the label is "none": since 2026-11-22, a
    $7,295 stop against an $8.6M crowd (0.08%) no longer reads as "longs exposed"."""
    if crowd_equity_usd <= 0:
        return "none"
    sell3 = next((f.forced_sell_usd for f in flows if abs(f.shock_pct + 3.0) < 1e-9), 0.0)
    buy3 = next((f.forced_buy_usd for f in flows if abs(f.shock_pct - 3.0) < 1e-9), 0.0)
    if max(sell3, buy3) < EXPOSED_SHARE * crowd_equity_usd:
        return "none"
    if sell3 > buy3 * 1.25:
        return "longs_exposed"
    if buy3 > sell3 * 1.25:
        return "shorts_exposed"
    return "balanced"


__all__ = ["DEFAULT_SHOCKS_PCT", "EXPOSED_SHARE", "Holder", "forced_flows", "trap_side"]
