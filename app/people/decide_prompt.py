"""The user message of the ``decide`` task. Pure.

JSON INPUT SCHEMA (``build_decide_user_prompt``, the user message of the ``decide`` task)
-----------------------------------------------------------------------------------------
{
  "me":        {"code", "archetype", "subtype", "backstory", "loss_tolerance_pct", "patience_days",
                "leverage", "cooling_off", "sizes": {"buy": {light, normal, heavy}, "sell": {...}},
                "friends": {code: relationship}, "follows": [{"code", "track"}], "tools": {...} | null},
  "asset":     {"symbol", "name", "unit"}                 (the coin of this run; wallet.units counts it),
  "market":    {"date", "close", "price_change_24h_pct", "price_change_7d_pct", "rsi", "volatility", "vol_regime"},
  "sentiment": {"overall", "trader", "asset", "fed", "politics"}   (each nullable),
  "my_pages":  {section: text} | null,
  "feed":      [{"from", "text", "when"}] | null         ,
  "seen_around": [{"from", "text", "followers", "why_you_see_it"}] | null   (people I do not read yet),
  "talk_of_the_town": {"recent_days": [text], "earlier_months": [text]} | null   (what the crowd talks about),
  "my_day_so_far": [{"time", "doing", "mood", "did", "note", "expected"}] | null   (my own wake-ups today),
  "my_last_outlook": {"date", "i_said_tomorrow", "i_said_this_week", "because", "would_change_my_mind",
                      "my_plan", "close_then", "close_now", "move_since_pct", "came_true"} | null,
  "wallet":    {... as the checklist prompt ...},
  "my_standing_orders": {"stop": {...}, "target": {...}, "rebalance": {...}, "dca": {...}} | null,
  "my_experience": [text] | null                        ,
  "my_journal": [text],
  "tool_results": [{"tool", "arguments", "result"}] | null
}
Every block is always present, null when empty, in this order; the hash of the message
is the stored ``input_hash``.
"""
from __future__ import annotations

import json

DECIDE_INPUT_BLOCKS: tuple[str, ...] = (
    "me", "asset", "market", "sentiment", "my_pages", "feed", "seen_around", "talk_of_the_town", "my_day_so_far",
    "my_last_outlook", "wallet",
    "my_standing_orders", "my_experience", "my_journal", "tool_results",
)


def build_decide_user_prompt(payload: dict) -> str:
    """The day as one JSON object, blocks in fixed order, missing blocks as null."""
    return json.dumps({block: payload.get(block) for block in DECIDE_INPUT_BLOCKS}, ensure_ascii=False)


__all__ = ["DECIDE_INPUT_BLOCKS", "build_decide_user_prompt"]
