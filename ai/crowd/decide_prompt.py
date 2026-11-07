"""The user message of the BTC ``decide`` task (plan 019 stage 3). Pure.

JSON INPUT SCHEMA (``build_decide_user_prompt``, the user message of the ``decide`` task)
-----------------------------------------------------------------------------------------
{
  "me":        {"code", "archetype", "subtype", "backstory", "loss_tolerance_pct", "patience_days",
                "leverage", "cooling_off", "sizes": {"buy": {light, normal, heavy}, "sell": {...}},
                "friends": {code: relationship}, "tools": {...} | null},
  "market":    {"date", "close", "price_change_24h_pct", "price_change_7d_pct", "rsi", "volatility", "vol_regime"},
  "sentiment": {"overall", "trader", "bitcoin", "fed", "politics"}   (each nullable),
  "my_pages":  {section: text} | null,
  "feed":      [{"from", "text", "when"}] | null          (stage 5; posts and DMs addressed to me),
  "wallet":    {... as the checklist prompt ...},
  "my_standing_orders": {"stop": {...}, "target": {...}, "rebalance": {...}, "dca": {...}} | null,
  "my_experience": [text] | null                         (stage 6; facts from my own trades),
  "my_journal": [text],
  "tool_results": [{"tool", "arguments", "result"}] | null   (stage 4)
}
Every block is always present, null when empty, in this order; the hash of the message
is the stored ``input_hash``.
"""
from __future__ import annotations

import json

DECIDE_INPUT_BLOCKS: tuple[str, ...] = (
    "me", "market", "sentiment", "my_pages", "feed", "wallet",
    "my_standing_orders", "my_experience", "my_journal", "tool_results",
)


def build_decide_user_prompt(payload: dict) -> str:
    """The day as one JSON object, blocks in fixed order, missing blocks as null."""
    return json.dumps({block: payload.get(block) for block in DECIDE_INPUT_BLOCKS}, ensure_ascii=False)


__all__ = ["DECIDE_INPUT_BLOCKS", "build_decide_user_prompt"]
