"""The six temperaments of KZAI's simulated crowd.

A report names temperaments, never one person: no persona code, life story or beliefs. This
module turns a code into its temperament and scrubs codes out of any text the desk reads.
"""
from __future__ import annotations

import re

TEMPERAMENTS = ("cautious_investor", "methodical_investor", "fomo_trader", "panic_seller", "speculator",
                "whale_accumulator")

_PREFIX = {"CAUT": "cautious_investor", "METH": "methodical_investor", "FOMO": "fomo_trader",
           "PANIC": "panic_seller", "SPEC": "speculator", "WHALE": "whale_accumulator"}

LABELS = {
    "en": {"cautious_investor": "cautious investors", "methodical_investor": "methodical investors",
           "fomo_trader": "FOMO traders", "panic_seller": "panic sellers", "speculator": "speculators",
           "whale_accumulator": "whales"},
    "tr": {"cautious_investor": "temkinli yatırımcılar", "methodical_investor": "metodik yatırımcılar",
           "fomo_trader": "FOMO'cular", "panic_seller": "panik satıcıları", "speculator": "spekülatörler",
           "whale_accumulator": "balinalar"},
}

_ONE = {"cautious_investor": "a cautious investor", "methodical_investor": "a methodical investor",
        "fomo_trader": "a FOMO trader", "panic_seller": "a panic seller", "speculator": "a speculator",
        "whale_accumulator": "a whale"}

PERSONA_CODE = re.compile(r"\b(CAUT|METH|FOMO|PANIC|SPEC|WHALE)-\d{1,3}\b")


def temperament_of(code: str | None) -> str | None:
    """``CAUT-10`` -> ``cautious_investor``; ``None`` for anything that is not a persona code."""
    if not code:
        return None
    return _PREFIX.get(str(code).split("-", 1)[0].upper())


def scrub(text: str | None) -> str | None:
    """Replace every persona code in a text with its temperament ("a cautious investor")."""
    if not text:
        return text
    return PERSONA_CODE.sub(lambda m: _ONE[_PREFIX[m.group(1)]], text)


def has_persona_code(text: str) -> bool:
    return bool(PERSONA_CODE.search(text or ""))


def label(temperament: str, lang: str) -> str:
    return LABELS.get(lang, LABELS["en"]).get(temperament, temperament.replace("_", " "))
