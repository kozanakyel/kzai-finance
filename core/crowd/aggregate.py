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


def belief_balance(
    rows: list[tuple[str | None, PersonaState, bool, bool]],
) -> dict:
    """What the awake people think, beside what their money did (plan 019 stage 3).

    ``rows`` are ``(read, state_after, can_buy, can_sell)`` per person. Heads are
    counted per read; the balance is equity-weighted (bullish − bearish) over the
    equity of everyone who gave a read, None when nobody did (never 0). Pent-up
    demand is the equity of bulls who cannot buy and the cash of bears who cannot
    sell: belief the ledger could not turn into an order. Nothing here enters the
    verdict.
    """
    heads = {"bullish": 0, "bearish": 0, "unclear": 0, "none": 0}
    equity_bull = equity_bear = equity_read = 0.0
    pent_buy = pent_sell = 0.0
    for read, state, can_buy, can_sell in rows:
        key = read if read in ("bullish", "bearish", "unclear") else "none"
        heads[key] += 1
        if key == "none":
            continue
        equity_read += state.equity_usd
        if key == "bullish":
            equity_bull += state.equity_usd
            if not can_buy:
                pent_buy += state.equity_usd
        elif key == "bearish":
            equity_bear += state.equity_usd
            if not can_sell:
                pent_sell += state.cash_usd
    n_read = heads["bullish"] + heads["bearish"] + heads["unclear"]
    return {
        "heads_bullish": heads["bullish"],
        "heads_bearish": heads["bearish"],
        "heads_unclear": heads["unclear"],
        "heads_no_read": heads["none"],
        "belief_balance_heads": round((heads["bullish"] - heads["bearish"]) / n_read, 4) if n_read else None,
        "belief_balance": round((equity_bull - equity_bear) / equity_read, 4) if equity_read > 0 else None,
        "pent_up_buy_usd": round(pent_buy, 2) if n_read else None,
        "pent_up_sell_usd": round(pent_sell, 2) if n_read else None,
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


def _own_rules_at_shock(persona: Persona, state: PersonaState, shocked: float) -> tuple[float, float] | None:
    """``(forced_sell_usd, forced_buy_usd)`` from the person's own standing orders at the
    shocked price (plan 019 stage 2), or None when the person has none and the archetype
    constants apply. Stops and targets sell their share; a rebalance band trades back to
    its target; schedules do not react to price."""
    from core.crowd.reflexes import btc_weight, effective_reflexes

    reflexes = effective_reflexes(persona.traits, state)
    if reflexes is None:
        return None
    sell = buy = 0.0
    held = state.btc_units > 0 and state.avg_entry
    pnl = (shocked - state.avg_entry) / state.avg_entry * 100 if held else None
    if pnl is not None and reflexes.stop_loss_pct is not None and pnl <= -reflexes.stop_loss_pct:
        sell = state.btc_units * shocked * reflexes.stop_sell_pct / 100.0
    elif pnl is not None and reflexes.take_profit_pct is not None and pnl >= reflexes.take_profit_pct:
        sell = state.btc_units * shocked * reflexes.take_profit_sell_pct / 100.0
    elif reflexes.rebalance is not None:
        shocked_state = state.model_copy(update={"equity_usd": state.cash_usd + state.btc_units * shocked})
        weight = btc_weight(shocked_state, shocked)
        band = reflexes.rebalance
        if weight is not None:
            equity = shocked_state.equity_usd
            if weight > band.target_btc_weight + band.band:
                sell = (weight - band.target_btc_weight) * equity
            elif weight < band.target_btc_weight - band.band:
                buy = min(state.cash_usd, (band.target_btc_weight - weight) * equity)
    return sell, buy


def forced_flows(
    personas: list[Persona],
    states: list[PersonaState],
    specs: dict[str, ArchetypeSpec],
    price: float,
    shocks_pct: tuple[float, ...] = DEFAULT_SHOCKS_PCT,
) -> list[ForcedFlow]:
    """What the crowd's own rules would do at each price shock, from real positions.

    Plan 019 stage 2: a person with standing orders (``traits["reflexes"]``, or stops
    and targets they asked for) is evaluated on exactly those — their stop sells its
    share, their target sells its share, their rebalance band trades back to target —
    at the shocked price. A person without them falls back to the archetype constants
    of plan 015: a downward shock past ``loss_tolerance_pct`` forces ``forced_sell_pct``
    of holdings, an upward shock makes a cash holder chase ``chase_pct``. Judgement is
    never assumed. This is the game theorist's payoff matrix, computed instead of narrated.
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
            own = _own_rules_at_shock(persona, state, shocked)
            if own is not None:
                sell, buy = own
                if sell > 0:
                    sell_usd += sell
                    n_sell += 1
                if buy > 0:
                    buy_usd += buy
                    n_buy += 1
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
