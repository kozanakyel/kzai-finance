"""The layered persona prompt stack: shared → archetype → sub-type → life → facts → card → memories → beliefs → voice.

The life, facts and memories layers exist only for a person whose life is written (``story.md``
in full, ``life.yaml``); everyone else gets the same six layers as before.

Pure string assembly. The texts come from the home folders and are handed in by the
caller (``app/people/homes.py`` reads the files; this module does no I/O). One system prompt is six layers; the task prompt says which
job the call is; the user message carries the day as JSON. The ``decide`` message
is built in ``decide_prompt.py``.

JSON INPUT SCHEMA (``build_reflect_user_prompt``, the user message of the ``reflect`` task)
-------------------------------------------------------------------------------------------
{
  "me":            {"code", "archetype", "subtype"},
  "asset":         {"symbol", "name", "unit"},
  "my_experience": [text]            (facts computed from my own ledger rows; never null here),
  "my_beliefs":    [text] | null     (what I wrote last Sunday),
  "my_journal":    [text],
  "week":          {"date", "close", "price_change_7d_pct"}
}

JSON INPUT SCHEMA (``build_onboard_prompt``, the user message of the ``onboard`` task)
-------------------------------------------------------------------------------------
{
  "code", "archetype", "subtype", "backstory",
  "traits":   {trait: number},
  "wallet":   {"initial_cash_usd", "initial_asset_fraction"},
  "reads":    {section: "full" | "headlines"},
  "reflexes": {...} | null,   "income": {...} | null,   "attention": {...} | null,
  "round":    "A" | "B" | null,
  "tools":    {...} | null,
  "social":   {"follows": [code], "friends": {code: relationship}, "groups": [name]} | null,
  "archetype_text": "<base.md>", "subtype_text": "<subtype .md>"
}
"""
from __future__ import annotations

import json

LAYER_SEPARATOR = "\n\n---\n\n"


def assemble_system_prompt(
    common: str,
    archetype_base: str,
    subtype: str,
    card: str,
    beliefs: list[str] | None = None,
    voice: str | None = None,
    task: str = "",
    life: str | None = None,
    memories: list[str] | None = None,
    facts: str | None = None,
    weeks: list[str] | None = None,
    months: list[str] | None = None,
) -> str:
    """The layers plus the task, shared first, personal last. Empty layers are skipped,
    never padded: a person without beliefs yet has no beliefs layer, and a person whose
    life is not written has neither a life nor a memories layer."""
    layers = [common.strip(), archetype_base.strip(), subtype.strip()]
    if life and life.strip():
        layers.append("# My life\n\n" + life.strip())
    if facts and facts.strip():
        layers.append("# The facts of my life\n\n" + facts.strip())
    if card.strip():
        layers.append("# My card\n\n" + card.strip())
    if memories:
        layers.append("# What stays with me\n\n" + "\n".join(f"- {m.strip()}" for m in memories if m.strip()))
    if months:
        layers.append("# My months, as I remember them\n\n" + "\n".join(f"- {m.strip()}" for m in months if m.strip()))
    if weeks:
        layers.append("# My last weeks, as I wrote them on Sundays\n\n" + "\n".join(f"- {w.strip()}" for w in weeks if w.strip()))
    elif beliefs:
        layers.append("# What I wrote to myself last Sunday\n\n" + "\n".join(f"- {b.strip()}" for b in beliefs if b.strip()))
    if voice and voice.strip():
        layers.append("# My voice\n\n" + voice.strip())
    if task.strip():
        layers.append(task.strip())
    return LAYER_SEPARATOR.join(layer for layer in layers if layer)


TALK_INPUT_BLOCKS: tuple[str, ...] = ("me", "asset", "group", "thread", "my_decision_today", "market")


def build_talk_user_prompt(payload: dict) -> str:
    """The evening group round: who I am, which group, what was said today and
    yesterday, what I did today, the market numbers I may cite. Blocks in fixed order."""
    return json.dumps({block: payload.get(block) for block in TALK_INPUT_BLOCKS}, ensure_ascii=False)


REFLECT_INPUT_BLOCKS: tuple[str, ...] = ("me", "asset", "my_experience", "my_beliefs", "my_journal", "week")
MONTH_INPUT_BLOCKS: tuple[str, ...] = ("me", "asset", "month", "my_weeks", "my_experience", "my_journal")
WAKE_INPUT_BLOCKS: tuple[str, ...] = (
    "me", "asset", "now", "market", "my_pages", "feed", "seen_around", "talk_of_the_town", "my_day_so_far", "my_journal",
)


def build_wake_user_prompt(payload: dict) -> str:
    """A wake-up between two closes: where I am, how I feel, what I came to do, what is out there."""
    return json.dumps({block: payload.get(block) for block in WAKE_INPUT_BLOCKS}, ensure_ascii=False)


def build_month_user_prompt(payload: dict) -> str:
    """The last day of the month: my weeks as I wrote them, the month's facts and journal."""
    return json.dumps({block: payload.get(block) for block in MONTH_INPUT_BLOCKS}, ensure_ascii=False)


def build_reflect_user_prompt(payload: dict) -> str:
    """The Sunday reflection: who I am, the facts of my own trading
    (``my_experience``, computed from the ledger), what I believed last week, my recent
    journal lines and the week's numbers. Blocks in fixed order, missing blocks as null."""
    return json.dumps({block: payload.get(block) for block in REFLECT_INPUT_BLOCKS}, ensure_ascii=False)


def build_repair_prompt(original_user_prompt: str, previous_answer: str, errors: list[str]) -> str:
    """The one repair turn: the same input, the person's last answer, and what the
    validator could not check. The answer must again be the full JSON object."""
    return json.dumps(
        {
            "input": json.loads(original_user_prompt),
            "your_previous_answer": previous_answer,
            "what_could_not_be_checked": errors,
            "instruction": (
                "Answer again with the full JSON object. Keep only evidence you can quote verbatim "
                "from your pages or name from a field in the input; drop or fix the rest. Numbers in a "
                "post or message must appear in the input."
            ),
        },
        ensure_ascii=False,
    )


def build_onboard_prompt(spec_payload: dict, archetype_text: str, subtype_text: str) -> str:
    """User message for the ``onboard`` task: the person's numbers plus the two texts
    the card has to be consistent with."""
    payload = {**spec_payload, "archetype_text": archetype_text, "subtype_text": subtype_text}
    return json.dumps(payload, ensure_ascii=False)


__all__ = [
    "MONTH_INPUT_BLOCKS",
    "build_month_user_prompt",
    "LAYER_SEPARATOR",
    "REFLECT_INPUT_BLOCKS",
    "TALK_INPUT_BLOCKS",
    "assemble_system_prompt",
    "build_onboard_prompt",
    "build_reflect_user_prompt",
    "build_repair_prompt",
    "build_talk_user_prompt",
]
