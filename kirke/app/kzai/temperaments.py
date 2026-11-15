"""The six temperaments of KZAI's simulated crowd.

A report names temperaments, never one person: no persona code, life story or beliefs. This
module turns a code into its temperament and scrubs codes out of any text the desk reads, in
every form the crowd writes them: ``FOMO-03``, ``fomo-03``, and lists such as
``FOMO-02, 05, 06 and 09`` (which become "four FOMO traders").
"""
from __future__ import annotations

import re

TEMPERAMENTS = ("cautious_investor", "methodical_investor", "fomo_trader", "panic_seller", "speculator",
                "whale_accumulator")

_PREFIX = {"CAUT": "cautious_investor", "METH": "methodical_investor", "FOMO": "fomo_trader",
           "PANIC": "panic_seller", "SPEC": "speculator", "WHALE": "whale_accumulator"}

LABELS = {"cautious_investor": "cautious investors", "methodical_investor": "methodical investors",
          "fomo_trader": "FOMO traders", "panic_seller": "panic sellers", "speculator": "speculators",
          "whale_accumulator": "whales"}

_ONE = {"cautious_investor": "a cautious investor", "methodical_investor": "a methodical investor",
        "fomo_trader": "a FOMO trader", "panic_seller": "a panic seller", "speculator": "a speculator",
        "whale_accumulator": "a whale"}

_WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
          11: "eleven", 12: "twelve"}

PERSONA_CODE = re.compile(r"\b(CAUT|METH|FOMO|PANIC|SPEC|WHALE)-\d{1,3}\b", re.IGNORECASE)

# A code followed by more of the same group, as full codes or as bare two-digit numbers:
# "FOMO-02, 05, 06 and 09", "fomo-02, fomo-08, fomo-05". A bare number is taken only when it cannot
# be a price, a decimal or a quantity ("SPEC-01, 81,500" and "FOMO-05, 8.1" keep their numbers).
_SEP = r"(?:\s*[,&/]\s*(?:(?:and|or)\s+)?|\s+(?:and|or)\s+)"
_UNIT = r"(?:days?|hours?|weeks?|months?|years?|percent|per|times|others?|more|of|k|bn|m|x|usd|btc|dollars?)\b"
_ITEM = rf"(?:\1-\d{{1,3}}\b|\d{{2}}(?!\d|[.,]\d|\s*%|\s+{_UNIT}))"
_LIST = re.compile(rf"\b(CAUT|METH|FOMO|PANIC|SPEC|WHALE)-\d{{1,3}}\b((?:{_SEP}{_ITEM})*)", re.IGNORECASE)
_ITEMS = re.compile(r"\d{1,3}\b")
_GROUPS = "|".join(re.escape(v) for v in LABELS.values())
_REPEAT = re.compile(rf"\b((?:\w+\s+)?(?:{_GROUPS}))(\s*,\s*)\1\b", re.IGNORECASE)
# The crowd also names each other by the number alone ("03 said hold", "same as 03 and 05"). A
# zero-padded number standing alone is such a name; a date, a time, a decimal or a percent is not.
_BARE = re.compile(r"(?<![\w.,:/%$#+-])0[1-9](?:(?:\s*[,&]\s*|\s+and\s+)0[1-9])*(?:'s)?(?![\w%]|[.,:/-]\d)")
_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
_MONTH_BEFORE = re.compile(rf"\b{_MONTHS}\.?$", re.IGNORECASE)
_MONTH_AFTER = re.compile(rf"^{_MONTHS}\b", re.IGNORECASE)


def temperament_of(code: str | None) -> str | None:
    """``CAUT-10`` -> ``cautious_investor``; ``None`` for anything that is not a persona code
    (a group channel such as ``fomo-chat`` is not a person)."""
    if not code:
        return None
    match = re.fullmatch(r"(CAUT|METH|FOMO|PANIC|SPEC|WHALE)-\d{1,3}", str(code).strip(), re.IGNORECASE)
    return _PREFIX[match.group(1).upper()] if match else None


def _people(match: re.Match) -> str:
    temperament = _PREFIX[match.group(1).upper()]
    n = 1 + len(_ITEMS.findall(match.group(2) or ""))
    if n == 1:
        return _ONE[temperament]
    return f"{_WORDS.get(n, str(n))} {LABELS[temperament]}"


def _members(match: re.Match) -> str:
    before, after = match.string[:match.start()].rstrip(), match.string[match.end():].lstrip()
    if _MONTH_BEFORE.search(before) or _MONTH_AFTER.match(after):
        return match.group(0)                                        # "Nov 03", "03 November": a date
    n = len(re.findall(r"0[1-9]", match.group(0)))
    phrase = "another member" if n == 1 else f"{_WORDS.get(n, str(n))} other members"
    if match.group(0).endswith("'s"):
        phrase += "'s" if n == 1 else "'"
    return phrase


def scrub(text: str | None) -> str | None:
    """Replace every persona code in a text with its temperament ("a cautious investor"); a list of
    codes becomes a count ("four FOMO traders"), and a count repeated by its own list is said once.
    A bare persona number ("03 said hold") becomes "another member"."""
    if not text:
        return text
    out = _LIST.sub(_people, text)
    out = _BARE.sub(_members, out)
    return _REPEAT.sub(r"\1", out)


def has_persona_code(text: str) -> bool:
    return bool(PERSONA_CODE.search(text or ""))


def label(temperament: str) -> str:
    return LABELS.get(temperament, temperament.replace("_", " "))
