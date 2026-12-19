"""KZAI's three arenas, and the altcoin crowds read side by side with Bitcoin's.

The same simulated people trade Bitcoin (the main arena), Ethereum and Starknet (the altcoin
arenas, since 2026-12-19), each coin from a separate $10M wallet and each coin its own record.
Kirke stays Bitcoin-first: the run's stored days (``days_of``) are Bitcoin's; the altcoin days are
fetched from KZAI's API only for the window asked, and never stored.
"""
from __future__ import annotations

import asyncio
from datetime import date
from typing import TYPE_CHECKING, Any

from app.crowd import compute
from app.kzai.client import kzai_get
from app.kzai.days import day_row, days_of
from app.shared.errors import ExternalAPIError

if TYPE_CHECKING:
    from app.runtime.state import RunState

# coin id -> (KZAI symbol, name, ticker)
COINS: dict[str, tuple[str, str, str]] = {
    "bitcoin": ("BTCUSDT", "Bitcoin", "BTC"),
    "ethereum": ("ETHUSDT", "Ethereum", "ETH"),
    "starknet": ("STRKUSDT", "Starknet", "STRK"),
}
ALTCOINS = ("ethereum", "starknet")
_ALIASES = {v[0].lower(): k for k, v in COINS.items()} | {v[2].lower(): k for k, v in COINS.items()} | {"eth": "ethereum", "strk": "starknet"}


def coin_id(coin: str | None) -> str:
    """bitcoin, ethereum or starknet; also takes BTC, ETHUSDT and the like. None means bitcoin."""
    if not coin:
        return "bitcoin"
    key = coin.strip().lower()
    key = _ALIASES.get(key, key)
    if key not in COINS:
        raise ValueError(f"unknown coin {coin!r}; use bitcoin, ethereum or starknet")
    return key


def symbol_of(coin: str | None) -> str:
    return COINS[coin_id(coin)][0]


async def _day(symbol: str, day: str) -> dict[str, Any] | None:
    try:
        _, raw = await kzai_get("day", day, symbol=symbol)
        return raw
    except ExternalAPIError:
        return None


async def coin_days(symbol: str, start: date | str | None = None, end: date | str | None = None) -> list[dict[str, Any]]:
    """One coin's stored days in the window, oldest first, as the API returned them. No days: []."""
    try:
        _, record = await kzai_get("record", symbol=symbol)
    except ExternalAPIError:
        return []
    dates = [d for d in (record.get("equity") or {}).get("dates") or []
             if (not start or d >= str(start)) and (not end or d <= str(end))]
    fetched = await asyncio.gather(*[_day(symbol, d) for d in dates])
    return [raw for raw in fetched if raw is not None]


async def days_for(state: "RunState", coin: str, start: date | str | None = None,
                   end: date | str | None = None) -> list[dict[str, Any]]:
    """Bitcoin from the run's stored days; an altcoin straight from the API."""
    if coin == "bitcoin":
        return await days_of(state)
    return await coin_days(COINS[coin][0], start, end)


def _flow_pct(row: dict[str, Any]) -> float | None:
    net, equity = row.get("net_flow_usd"), row.get("crowd_equity_usd")
    return round(net / equity * 100, 2) if net is not None and equity else None


def side_by_side(days_by_coin: dict[str, list[dict[str, Any]]], start: date | str, end: date | str) -> dict[str, Any]:
    """The three crowds over one window: totals per coin, the days side by side, and the days the
    crowds split (one bought while another sold on the same news)."""
    lo, hi = str(start), str(end)
    coins: list[dict[str, Any]] = []
    rows_by_coin: dict[str, dict[str, dict[str, Any]]] = {}
    flows_by_coin: dict[str, dict[str, dict[str, float]]] = {}
    for coin, days in days_by_coin.items():
        rows = {r["date"]: r for r in (day_row(d) for d in days) if lo <= r["date"] <= hi}
        rows_by_coin[coin] = rows
        symbol, name, _ = COINS[coin]
        if not rows:
            coins.append({"coin": coin, "name": name, "n_days": 0, "note": "no stored day in this window"})
            continue
        totals = compute.week_totals(days, lo, hi)
        temps = compute.flow_by_temperament(days, lo, hi)["temperaments"]
        flows_by_coin[coin] = {}
        for d in days:
            dd = d["run"]["simulation_date"]
            if lo <= dd <= hi:
                flows_by_coin[coin][dd] = {f.get("archetype"): f.get("net_usd") or 0
                                           for f in ((d["run"].get("payload") or {}).get("cohort_flows") or [])}
        close = totals.get("btc_close_the_crowd_saw") or {}
        coins.append({
            "coin": coin, "name": name, "symbol": symbol, "n_days": len(rows), "first_day": min(rows), "last_day": max(rows),
            "close_the_crowd_saw": close, "coin_change_pct": totals.get("btc_change_pct"),
            "verdict_counts": totals.get("verdict_counts"), "buy_usd": totals.get("buy_usd"), "sell_usd": totals.get("sell_usd"),
            "net_flow_usd": totals.get("net_flow_usd"), "crowd_equity_change_pct": totals.get("crowd_equity_change_pct"),
            "stop_loss_share_of_selling_pct": totals.get("stop_loss_share_of_selling_pct"),
            "net_usd_by_temperament": {t["temperament"]: t["net_usd"] for t in temps if t["n_people"]},
        })
    dates = sorted({d for rows in rows_by_coin.values() for d in rows})
    by_day, splits = [], []
    for d in dates:
        cell = {c: {"verdict": rows[d]["verdict"], "net_flow_pct_of_equity": _flow_pct(rows[d]),
                    "day_move_pct": rows[d].get("change_24h_pct"), "sellers": rows[d].get("sellers"),
                    "buyers": rows[d].get("buyers")}
                for c, rows in rows_by_coin.items() if d in rows}
        by_day.append({"date": d, **cell})
        verdicts = {c: v["verdict"] for c, v in cell.items()}
        flows = [v["net_flow_pct_of_equity"] for v in cell.values() if v["net_flow_pct_of_equity"] is not None]
        if len(cell) > 1 and len(set(verdicts.values())) > 1 and any(v != "neutral" for v in verdicts.values()):
            temps = set().union(*(flows_by_coin.get(c, {}).get(d, {}).keys() for c in cell))
            opposite = []
            for t in sorted(t for t in temps if t):
                signs = {c: flows_by_coin.get(c, {}).get(d, {}).get(t, 0) for c in cell}
                if any(v > 0 for v in signs.values()) and any(v < 0 for v in signs.values()):
                    opposite.append({"temperament": t, "net_usd": {c: round(v, 2) for c, v in signs.items()}})
            splits.append({"date": d, "verdicts": verdicts,
                           "gap_pct_of_equity": round(max(flows) - min(flows), 2) if len(flows) > 1 else None,
                           "same_temperament_opposite_moves": opposite})
    splits.sort(key=lambda s: -(s["gap_pct_of_equity"] or 0))
    summary = {"from": lo, "to": hi, "n_days": len(by_day), "n_splits": len(splits),
               "sharpest_split": splits[0]["date"] if splits else None,
               "days_stored": {c["coin"]: c.get("n_days", 0) for c in coins}}
    return {
        "start": lo, "end": hi, "summary": summary, "coins": coins, "by_day": by_day, "splits": splits,
        "sharpest_split": splits[0]["date"] if splits else None,
        "n_days_all_agree": sum(1 for r in by_day if len({v["verdict"] for k, v in r.items() if k != "date"}) == 1
                                and len(r) > 2),
        "verdict_counts_all": {c["coin"]: c.get("verdict_counts") for c in coins},
        "how_to_read": ("The same 38 simulated people trade each coin from a separate $10M wallet, reading the same "
                        "global newspaper plus each coin's own desk. A split is a day the crowds' verdicts differ on the "
                        "same news; same_temperament_opposite_moves names temperaments that bought one coin and sold "
                        "another that day. Compare coins side by side; never add their money or hit counts together."),
    }
