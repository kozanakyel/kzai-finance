"""Crowd-level money: who supplied the day's dollars, herding, and the verdict.

The verdict has one input, net flow over equity. No language model votes.
"""
from __future__ import annotations

from collections.abc import Iterable

from app.finance.models import AUTOMATIC_SOURCES, FlowPart, FlowSplit, Order, OrderSide, RuleFlow, WalletState

DEFAULT_VERDICT_MARGIN = 0.01        # 1% of crowd equity moved net = a direction


DEFAULT_IMPACT_COEFFICIENT = 0.5     # 1% of equity net flow ~ 0.5% price move (disclosed model)


def cohort_flows(pairs: list[tuple[str, Order]]) -> list[dict]:
    """Net flow by archetype: who supplied the day's dollars.

    This is the honest "what made the verdict" table (owner decision
    2026-09-21): the verdict has one input, net flow over equity, so the only
    decomposition that means anything is net flow by cohort. Sorted by |net|
    descending so the cohort that moved the verdict comes first. Holders
    contribute zero dollars and appear with their head count only.
    """
    by_arch: dict[str, list[Order]] = {}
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
    orders: list[Order],
    states_after: list[WalletState],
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


def _flow_part(orders: list[Order], equity_usd: float) -> dict:
    buys = [o.usd for o in orders if o.side == OrderSide.BUY]
    sells = [-o.usd for o in orders if o.side == OrderSide.SELL]
    net = sum(buys) - sum(sells)
    return {
        "n_buys": len(buys), "n_sells": len(sells),
        "buy_usd": round(sum(buys), 2), "sell_usd": round(sum(sells), 2), "net_usd": round(net, 2),
        "flow_ratio": round(net / equity_usd, 6) if equity_usd > 0 else 0.0,
    }


def split_flows(
    orders: Iterable[tuple[str, str, Order]], equity_usd: float, margin: float = DEFAULT_VERDICT_MARGIN
) -> FlowSplit:
    """The day's flow in two parts, from ``(order_source, trigger, order)`` rows.

    Both parts are divided by the day's own equity, so their ratios add up to the ratio
    the verdict was read from.
    """
    own: list[Order] = []
    by_rule: dict[str, list[Order]] = {}
    for source, trigger, order in orders:
        if order.side == OrderSide.HOLD:
            continue
        if source in AUTOMATIC_SOURCES:
            by_rule.setdefault(trigger, []).append(order)
        else:
            own.append(order)
    automatic = [o for filled in by_rule.values() for o in filled]
    own_part = FlowPart(**_flow_part(own, equity_usd))
    verdict = verdict_from_flow(_flow_part(own + automatic, equity_usd)["flow_ratio"], margin)
    own_verdict = verdict_from_flow(own_part.flow_ratio, margin)
    rules = [RuleFlow(rule=rule, **_flow_part(filled, equity_usd)) for rule, filled in by_rule.items()]
    return FlowSplit(
        own=own_part,
        automatic=FlowPart(**_flow_part(automatic, equity_usd)),
        rules=sorted(rules, key=lambda r: (-abs(r.net_usd), r.rule)),
        verdict=verdict, own_verdict=own_verdict, automatic_changed_verdict=own_verdict != verdict,
    )


def crowd_implied_move_pct(
    flow_ratio: float, coefficient: float = DEFAULT_IMPACT_COEFFICIENT
) -> float:
    """A disclosed linear impact model: percent move implied by net flow."""
    return round(flow_ratio * 100.0 * coefficient, 4)
