"""The layered persona prompt stack (plan 019): shared → archetype → sub-type → card → beliefs → voice.

Pure string assembly. The texts come from the home folders and are handed in by the
caller (``ai/services/crowd/persona_homes.py`` reads the files; prompt modules do no
I/O). One system prompt is six layers; the task prompt says which job the call is;
the user message carries the day as JSON.

JSON INPUT SCHEMA (``build_onboard_prompt``, the user message of the ``onboard`` task)
-------------------------------------------------------------------------------------
{
  "code", "archetype", "subtype", "backstory",
  "traits":   {trait: number},
  "wallet":   {"initial_cash_usd", "initial_btc_fraction"},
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
) -> str:
    """Six layers plus the task, shared first, personal last. Empty layers are skipped,
    never padded: a person without beliefs yet has no beliefs layer."""
    layers = [common.strip(), archetype_base.strip(), subtype.strip()]
    if card.strip():
        layers.append("# My card\n\n" + card.strip())
    if beliefs:
        layers.append("# My beliefs (from my last reflection)\n\n" + "\n".join(f"- {b.strip()}" for b in beliefs if b.strip()))
    if voice and voice.strip():
        layers.append("# My voice\n\n" + voice.strip())
    if task.strip():
        layers.append(task.strip())
    return LAYER_SEPARATOR.join(layer for layer in layers if layer)


def build_onboard_prompt(spec_payload: dict, archetype_text: str, subtype_text: str) -> str:
    """User message for the ``onboard`` task: the person's numbers plus the two texts
    the card has to be consistent with."""
    payload = {**spec_payload, "archetype_text": archetype_text, "subtype_text": subtype_text}
    return json.dumps(payload, ensure_ascii=False)


__all__ = ["LAYER_SEPARATOR", "assemble_system_prompt", "build_onboard_prompt"]
