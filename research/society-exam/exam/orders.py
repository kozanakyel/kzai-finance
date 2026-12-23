"""Who wrote each order, and does the split add up to the ledger."""
from __future__ import annotations

import pandas as pd

TONIGHT, OWN_STANDING, FILE_RULE, NO_ORDER = "tonight", "own_standing_order", "persona_file_rule", "no_order"
STANDING_KIND = {"stop_loss": "stop", "take_profit": "target"}
CENT = 0.01


def author(order_source: str, trigger: str, standing_orders: list[dict] | None) -> str:
    """Tonight's answer, a stop or target the person wrote earlier, or a rule we wrote in
    their persona file. A person's own stop or target replaces the file's, so when one is
    on record it is the one that fired."""
    if order_source == "decision":
        return TONIGHT
    if order_source == "asleep":
        return NO_ORDER
    if order_source not in ("reflex", "schedule"):
        raise ValueError(f"unknown order source {order_source!r}")
    kind = STANDING_KIND.get(trigger)
    own = kind is not None and any(o["kind"] == kind for o in standing_orders or [])
    return OWN_STANDING if own else FILE_RULE


def with_author(people: pd.DataFrame) -> pd.DataFrame:
    orders = people.state_before.map(lambda s: s.get("standing_orders"))
    return people.assign(author=[author(*row) for row in zip(people.order_source, people.trigger, orders)])


def split(people: pd.DataFrame) -> pd.DataFrame:
    """Dollars traded by author: orders, bought, sold, gross and share of gross."""
    traded = with_author(people)
    traded = traded[traded.fill_usd != 0]
    table = traded.groupby("author").fill_usd.agg(
        orders="size", bought=lambda x: x[x > 0].sum(), sold=lambda x: -x[x < 0].sum())
    table["gross"] = table.bought + table.sold
    table["share_pct"] = table.gross / table.gross.sum() * 100
    return table


def reconcile(people: pd.DataFrame, runs: pd.DataFrame) -> dict:
    """Largest gap, in dollars (or coins), of four checks against the ledger."""
    split_by_night = with_author(people).pivot_table(
        index="night", columns="author", values="fill_usd", aggfunc="sum", fill_value=0.0).sum(axis=1)
    net = runs.set_index("night").net_flow_usd
    bought = people[people.fill_usd > 0].groupby("night").fill_usd.sum().reindex(net.index, fill_value=0.0)
    sold = -people[people.fill_usd < 0].groupby("night").fill_usd.sum().reindex(net.index, fill_value=0.0)
    ledger = runs.set_index("night")
    # A buy pays its fee out of the amount spent; a sale pays it out of the proceeds.
    fee_on_top = people.fee_usd.where(people.fill_usd < 0, 0.0)
    cash_gap = people.cash_before - people.fill_usd - fee_on_top - people.cash_after
    ordered = people.sort_values(["persona_code", "night"])
    carried = ordered.groupby("persona_code").cash_after.shift(1) + ordered.deposit_usd - ordered.cash_before
    return {
        "nights": len(net),
        "net_flow_gap_usd": float((split_by_night - net).abs().max()),
        "bought_gap_usd": float((bought - ledger.buy_usd).abs().max()),
        "sold_gap_usd": float((sold - ledger.sell_usd).abs().max()),
        "wallet_cash_gap_usd": float(cash_gap.abs().max()),
        "wallet_coin_gap": float((people.units_before + people.fill_units - people.units_end).abs().max()),
        "overnight_cash_gap_usd": float(carried.abs().max()),
    }
