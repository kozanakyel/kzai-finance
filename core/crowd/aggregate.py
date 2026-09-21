"""Crowd-level arithmetic: flows, herding, the market-maker book, the payoff matrix.

Everything here replaces something the old chain asked a language model for.
The market maker is a book that takes the other side of net flow; the game
theorist is a payoff matrix computed from the personas' own rules. Neither votes.
"""
from __future__ import annotations

from core.domain.crowd import (
    ArchetypeSpec,
    ForcedFlow,
    MarketMakerBook,
    OrderSide,
    Persona,
    PersonaOrder,
    PersonaState,
)

DEFAULT_VERDICT_MARGIN = 0.01        # 1% of crowd equity moved net = a direction
DEFAULT_IMPACT_COEFFICIENT = 0.5     # 1% of equity net flow ~ 0.5% price move (disclosed model)
DEFAULT_SHOCKS_PCT = (-5.0, -3.0, 3.0, 5.0)


def cohort_flows(pairs: list[tuple[str, PersonaOrder]]) -> list[dict]:
    """Net flow by archetype: who supplied the day's dollars.

    This is the honest "what made the verdict" table (owner decision
    2026-09-21): the verdict has one input, net flow over equity, so the only
    decomposition that means anything is net flow by cohort. Sorted by |net|
    descending so the cohort that moved the verdict comes first. Holders
    contribute zero dollars and appear with their head count only.
    """
    by_arch: dict[str, list[PersonaOrder]] = {}
    for archetype, order in pairs:
        by_arch.setdefault(archetype, []).append(order)
    rows = []
    for archetype, orders in by_arch.items():
        buy = sum(o.usd for o in orders if o.side == OrderSide.BUY)
        sell = sum(-o.usd for o in orders if o.side == OrderSide.SELL)
        rows.append(
            {
                "archetype": archetype,
                "n": len(orders),
                "buys": sum(1 for o in orders if o.side == OrderSide.BUY),
                "sells": sum(1 for o in orders if o.side == OrderSide.SELL),
                "holds": sum(1 for o in orders if o.side == OrderSide.HOLD),
                "buy_usd": round(buy, 2),
                "sell_usd": round(sell, 2),
                "net_usd": round(buy - sell, 2),
            }
        )
    return sorted(rows, key=lambda r: (-abs(r["net_usd"]), r["archetype"]))


def aggregate_flows(
    orders: list[PersonaOrder],
    states_after: list[PersonaState],
) -> dict:
    """Dollar flows and head counts for one day.

    ``capital_herding`` is null when nobody traded — an unmeasured statistic, not 0.
    """
    buy_usd = sum(o.usd for o in orders if o.side == OrderSide.BUY)
    sell_usd = sum(-o.usd for o in orders if o.side == OrderSide.SELL)
    net = buy_usd - sell_usd
    gross = buy_usd + sell_usd
    equity = sum(s.equity_usd for s in states_after)
    heads_buy = sum(1 for o in orders if o.side == OrderSide.BUY)
    heads_sell = sum(1 for o in orders if o.side == OrderSide.SELL)
    heads_hold = len(orders) - heads_buy - heads_sell
    n = len(orders)
    return {
        "buy_usd": round(buy_usd, 2),
        "sell_usd": round(sell_usd, 2),
        "net_flow_usd": round(net, 2),
        "gross_flow_usd": round(gross, 2),
        "crowd_equity_usd": round(equity, 2),
        "flow_ratio": round(net / equity, 6) if equity > 0 else 0.0,
        "activity_ratio": round(gross / equity, 6) if equity > 0 else 0.0,
        "heads_buy": heads_buy,
        "heads_sell": heads_sell,
        "heads_hold": heads_hold,
        "headcount_herding": round((heads_buy - heads_sell) / n, 4) if n else None,
        "capital_herding": round((buy_usd - sell_usd) / gross, 4) if gross > 0 else None,
    }


def verdict_from_flow(flow_ratio: float, margin: float = DEFAULT_VERDICT_MARGIN) -> str:
    """Neutral is the default; a direction needs net flow beyond ``margin`` of equity."""
    if flow_ratio > margin:
        return "bullish"
    if flow_ratio < -margin:
        return "bearish"
    return "neutral"


def crowd_implied_move_pct(
    flow_ratio: float, coefficient: float = DEFAULT_IMPACT_COEFFICIENT
) -> float:
    """A disclosed linear impact model: percent move implied by net flow."""
    return round(flow_ratio * 100.0 * coefficient, 4)


def update_market_maker(
    book: MarketMakerBook,
    orders: list[PersonaOrder],
    price: float,
    fee_bps: float = 10.0,
) -> MarketMakerBook:
    """The book takes the other side of every fill and pockets the fee.

    Crowd buys BTC -> book sells it (inventory down, cash up). Marked at ``price``.
    Its P&L over time is read off ``equity_usd`` by the evaluator; nothing here
    forecasts anything.
    """
    net_btc = sum(o.btc for o in orders)          # crowd's net BTC bought
    net_usd = sum(o.usd for o in orders)          # crowd's net USD paid
    fees = sum(o.fee_usd for o in orders)
    inventory = book.inventory_btc - net_btc
    cash = book.cash_usd + net_usd + fees
    return MarketMakerBook(
        inventory_btc=inventory,
        cash_usd=round(cash, 2),
        equity_usd=round(cash + inventory * price, 2),
        fee_income_usd=round(book.fee_income_usd + fees, 4),
    )


def forced_flows(
    personas: list[Persona],
    states: list[PersonaState],
    specs: dict[str, ArchetypeSpec],
    price: float,
    shocks_pct: tuple[float, ...] = DEFAULT_SHOCKS_PCT,
) -> list[ForcedFlow]:
    """What the crowd's own rules would do at each price shock, from real positions.

    A downward shock forces a sale from every holder whose unrealized P&L after the
    shock breaks their ``loss_tolerance_pct`` trait; an upward shock forces a chase
    from every cash-holding member whose archetype has a ``chase_pct``. This is the
    game theorist's payoff matrix, computed instead of narrated.
    """
    out: list[ForcedFlow] = []
    for shock in shocks_pct:
        shocked = price * (1 + shock / 100.0)
        sell_usd = 0.0
        buy_usd = 0.0
        n_sell = 0
        n_buy = 0
        for persona, state in zip(personas, states):
            spec = specs.get(persona.archetype)
            if spec is None:
                continue
            tolerance = float(persona.traits.get("loss_tolerance_pct", 8.0))
            if shock < 0 and state.btc_units > 0 and state.avg_entry:
                pnl_after = (shocked - state.avg_entry) / state.avg_entry * 100
                if pnl_after <= -tolerance and spec.forced_sell_pct > 0:
                    sell_usd += state.btc_units * shocked * spec.forced_sell_pct / 100.0
                    n_sell += 1
            if shock > 0 and state.cash_usd > 0 and spec.chase_pct > 0:
                buy_usd += state.cash_usd * spec.chase_pct / 100.0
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
    means the long crowd is the one that gets hunted, and vice versa."""
    if crowd_equity_usd <= 0:
        return "none"
    sell3 = next((f.forced_sell_usd for f in flows if abs(f.shock_pct + 3.0) < 1e-9), 0.0)
    buy3 = next((f.forced_buy_usd for f in flows if abs(f.shock_pct - 3.0) < 1e-9), 0.0)
    if sell3 == 0 and buy3 == 0:
        return "none"
    if sell3 > buy3 * 1.25:
        return "longs_exposed"
    if buy3 > sell3 * 1.25:
        return "shorts_exposed"
    return "balanced"
