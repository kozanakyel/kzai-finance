"""What the pilots cost, from the price of the stored Bitcoin decisions.

`batch` is the same call through Anthropic's Message Batches API (Haiku 5.5: $0.05 in and $0.25 out
per million tokens, half the normal price), counted without any cache savings.
Lines marked as plan figures are estimates carried over from plan v2.
"""
from __future__ import annotations

import json

from exam import data

BATCH_IN, BATCH_OUT = 0.05e-6, 0.25e-6
BUDGET = 26.0
STOP_TRUTH, NO_LEADER, SECOND_MODEL = 0.5, 0.4, 3.7      # plan figures; the second model has no batch price


def call_prices() -> dict[str, float]:
    rows = [r for r in data.read_rows("decide-prompts-2026-11-23_12-22.jsonl.gz") if r["environment"] == "server"]
    btc = []
    for row in rows:
        payload = json.loads(row["input"]) if isinstance(row["input"], str) else row["input"]
        if json.loads(payload["prompt"])["asset"]["symbol"] == data.SYMBOL:
            btc.append(row)
    nights = len({row["sessionId"] for row in btc})
    tokens_in = sum(r["usageDetails"]["input"] for r in btc) / len(btc)
    tokens_out = sum(r["usageDetails"]["output"] for r in btc) / len(btc)
    return {"normal": sum(r["totalCost"] for r in btc) / len(btc),
            "batch": tokens_in * BATCH_IN + tokens_out * BATCH_OUT,
            "people_per_live_night": len(btc) / nights}


def steps(prices: dict[str, float], way: str) -> dict[str, float]:
    """Paired Pilot A, its confirmation, and Pilots B and C on 10 nights."""
    everyone = prices[way] * data.N_PEOPLE                       # same wallet: all 38 are asked
    live = prices[way] * prices["people_per_live_night"]         # replayed live night: those who were asked
    share = 0.5 if way == "batch" else 1.0
    result = {
        "pilot_a": everyone * 4 * 10,
        "pilot_b": live * 4 * 10 + STOP_TRUTH * share,           # three new cells and one exact repeat
        "pilot_c": live * 2 * 10 + NO_LEADER * share + SECOND_MODEL,
        "confirm_a": everyone * 4 * 20,
    }
    return {**result, "total": sum(result.values())}


def summary() -> dict:
    prices = call_prices()
    return {"per_call": prices, "budget": BUDGET, **{way: steps(prices, way) for way in ("normal", "batch")}}
