"""Grounding validator for a judgement decision (plan 019 stage 3). Pure.

The decide prompt asks for evidence that can be checked against the input the person
was given: a quote must be in the page or post it names, a value must be the number in
the field it names. This module does that check on the parsed answer and the payload
(the user message as a dict). It never calls a model.

Outcomes:
* ``errors`` non-empty -> the answer is ungrounded; the agent gets one repair turn and
  then records a flagged HOLD. An unverifiable evidence item is a hard failure because
  a person who cites what they did not read is not deciding from their pages.
* ``notes`` -> soft problems the validator fixed itself: a post or a message carrying a
  number that is not in the input is dropped (words are cheap; invented numbers are not),
  an unknown friend is dropped, text is clipped to 280 characters.
"""
from __future__ import annotations

import math
import re
from typing import Any

from pydantic import BaseModel, Field

from core.domain.crowd import (
    CONVICTIONS,
    JUDGEMENT_TRIGGER,
    READS,
    DirectMessage,
    Evidence,
    OrderSide,
    PersonaDecision,
    StandingOrder,
)

MIN_QUOTE_CHARS = 6
MAX_EVIDENCE = 6
MAX_TEXT = 280
# A number is bounded by non-word characters: "24h" and "$950m" are units, not numbers.
_NUMBER = re.compile(r"(?<![\w.])[-+]?\$?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w.])|(?<![\w.])[-+]?\$?\d+(?:\.\d+)?(?![\w.])")
_WS = re.compile(r"\s+")


class ValidationResult(BaseModel):
    decision: PersonaDecision
    errors: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


_PUNCT = re.compile(r"[^\w\s%$.+-]", re.UNICODE)
_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…|\[\.\.\.\]|\[…\])\s*")
_BLOCKS_WITH_NUMBERS = ("market", "sentiment", "wallet", "me", "my_standing_orders")


def _norm(text: str) -> str:
    """Case, whitespace, curly quotes and dashes folded; punctuation other than the
    characters that carry a number dropped. Quotes are matched on this form, so a
    paraphrase still fails but a dropped comma or a straightened quote does not."""
    text = (text or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = text.replace("—", "-").replace("–", "-")
    text = _PUNCT.sub(" ", text)
    return _WS.sub(" ", text).strip().lower()


def _clean_source(source: str) -> str:
    """``market.<price_change_24h_pct>`` -> ``market.price_change_24h_pct``; ``my_pages["x"]`` -> ``my_pages.x``."""
    src = source.strip().replace("<", "").replace(">", "").replace("`", "")
    src = re.sub(r"\[['\"]?([\w-]+)['\"]?\]", r".\1", src)
    return src.strip(".")


def _leaf_numbers(value: Any, out: list[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        if math.isfinite(float(value)):
            out.append(float(value))
    elif isinstance(value, dict):
        for v in value.values():
            _leaf_numbers(v, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            _leaf_numbers(v, out)
    elif isinstance(value, str):
        for m in _NUMBER.findall(value):
            try:
                out.append(float(m.replace("$", "").replace(",", "")))
            except ValueError:
                pass


def input_numbers(payload: dict) -> list[float]:
    """Every number in the input, as floats, including the ones written inside the pages."""
    out: list[float] = []
    _leaf_numbers(payload, out)
    return out


def _number_in_input(value: float, numbers: list[float]) -> bool:
    """A cited number is in the input if some input number equals it after rounding
    either side to the precision the person used (so 61.2 matches 61.23, 4000 matches
    4000.0, 4.7 matches 4.74) — never if it is merely close."""
    for n in numbers:
        for candidate in (n, -n):          # "down 2.4%" cites -2.4; the sign lives in the words
            if candidate == value:
                return True
            for digits in (0, 1, 2):
                if round(candidate, digits) == round(value, digits) and abs(candidate - value) <= 0.5 * 10 ** -digits + 1e-9:
                    return True
    return False


def _texts_at(payload: dict, source: str) -> list[str]:
    """The texts a quote source names: ``my_pages.<section>``, ``feed`` / ``feed[n]``,
    ``tool_results`` / ``tool_results[n]``, ``my_journal``, ``my_experience``. A bare
    section name, or ``<block>.<section>`` with a section that exists, is read as the page."""
    src = source.strip()
    pages = payload.get("my_pages") or {}
    if src == "my_pages":
        return [t for t in pages.values() if t]
    if src.startswith("my_pages."):
        text = pages.get(src.split(".", 1)[1])
        return [text] if text else []
    tail = src.rsplit(".", 1)[-1]
    if tail in pages and pages[tail]:
        return [pages[tail]]
    for block, key in (("feed", "text"), ("tool_results", "result")):
        m = re.match(rf"^{block}(?:[.\[](\d+)\]?)?$", src)
        if m:
            items = payload.get(block) or []
            if m.group(1) is None:
                picked = items
            else:
                try:
                    picked = [items[int(m.group(1))]]
                except (ValueError, IndexError):
                    return []
            out = []
            for item in picked:
                if isinstance(item, dict):
                    val = item.get(key)
                    out.append(val if isinstance(val, str) else str(val))
                else:
                    out.append(str(item))
            return out
    if src in ("my_journal", "my_experience"):
        return [str(x) for x in (payload.get(src) or [])]
    return []


def _field_at(payload: dict, source: str) -> tuple[bool, Any]:
    """``(found, value)`` for a dotted path like ``market.rsi`` or ``wallet.cash_usd``."""
    node: Any = payload
    for part in source.strip().split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return False, None
    return True, node


def _quote_in_texts(quote: str, texts: list[str]) -> bool:
    """Every fragment of the quote (split on an ellipsis) is in one of the texts."""
    fragments = [f for f in _ELLIPSIS.split(quote) if _norm(f)]
    if not fragments:
        return False
    normed = [_norm(t) for t in texts]
    return all(any(_norm(f) in t for t in normed) for f in fragments)


def _numbers_in_block(payload: dict, source: str) -> list[float] | None:
    """The numbers under a numeric block or field (``market``, ``market.rsi``, ``wallet``…),
    or None when the source is not such a block."""
    src = source.split(".", 1)[0]
    if src not in _BLOCKS_WITH_NUMBERS:
        return None
    found, node = _field_at(payload, source)
    if not found:
        found, node = _field_at(payload, src)
        if not found:
            return None
    out: list[float] = []
    _leaf_numbers(node, out)
    return out


def check_evidence(items: list[dict], payload: dict) -> tuple[list[Evidence], list[str]]:
    kept: list[Evidence] = []
    errors: list[str] = []
    if not items:
        errors.append("no evidence given")
        return kept, errors
    for raw in items[:MAX_EVIDENCE]:
        if not isinstance(raw, dict):
            errors.append(f"evidence item is not an object: {str(raw)[:60]}")
            continue
        source = _clean_source(str(raw.get("source", "") or ""))
        quote = raw.get("quote")
        value = raw.get("value")
        # A number written under "quote" against a numeric block (and not a page) is a value citation.
        if (quote not in (None, "") and source.split(".", 1)[0] in _BLOCKS_WITH_NUMBERS
                and not _texts_at(payload, source)):
            cited: list[float] = []
            _leaf_numbers(str(quote), cited)
            if cited and value is None:
                value, quote = (cited[0] if len(cited) == 1 else str(quote)), None
        if quote not in (None, ""):
            quote = str(quote)
            if len(_norm(quote)) < MIN_QUOTE_CHARS:
                errors.append(f"quote too short to check ({source})")
                continue
            texts = _texts_at(payload, source)
            if not texts:
                errors.append(f"quote names a source that is not in the input: {source}")
                continue
            if not _quote_in_texts(quote, texts):
                errors.append(f"quote is not in {source}: {quote[:80]!r}")
                continue
            kept.append(Evidence(source=source, quote=quote[:400]))
        elif value is not None:
            found, actual = _field_at(payload, source)
            if not found:
                # ``market`` with a dict or a string of numbers: every number must be in the block.
                block_numbers = _numbers_in_block(payload, source)
                if block_numbers is None:
                    errors.append(f"value names a field that is not in the input: {source}")
                    continue
                cited = []
                _leaf_numbers(value, cited)
                if not cited:
                    errors.append(f"value for {source} carries no number: {str(value)[:60]!r}")
                    continue
                missing = [c for c in cited if not _number_in_input(c, block_numbers)]
                if missing:
                    errors.append(f"value for {source} cites {missing[:3]}, which is not in that block")
                    continue
                kept.append(Evidence(source=source, value=cited[0] if len(cited) == 1 else str(value)[:120]))
                continue
            if isinstance(actual, dict):
                cited = []
                _leaf_numbers(value, cited)
                block_numbers = []
                _leaf_numbers(actual, block_numbers)
                missing = [c for c in cited if not _number_in_input(c, block_numbers)]
                if not cited or missing:
                    errors.append(f"value for {source} cites {missing[:3] or value!r}, which is not in that block")
                    continue
                kept.append(Evidence(source=source, value=cited[0] if len(cited) == 1 else str(value)[:120]))
                continue
            if isinstance(actual, (int, float)) and not isinstance(actual, bool):
                cited_numbers: list[float] = []
                _leaf_numbers(value, cited_numbers)
                if len(cited_numbers) != 1:
                    errors.append(f"value for {source} is not one number: {value!r}")
                    continue
                cited_number = cited_numbers[0]
                if not _number_in_input(cited_number, [float(actual)]):
                    errors.append(f"value for {source} is {value!r}, the input says {actual!r}")
                    continue
                kept.append(Evidence(source=source, value=cited_number))
            else:
                if _norm(str(value)) != _norm(str(actual)):
                    errors.append(f"value for {source} is {value!r}, the input says {actual!r}")
                    continue
                kept.append(Evidence(source=source, value=str(actual)))
        else:
            errors.append(f"evidence item has neither quote nor value ({source})")
    if not kept and not errors:
        errors.append("no evidence given")
    return kept, errors


def _ground_text(text: str | None, numbers: list[float], label: str, notes: list[str]) -> str | None:
    if not text:
        return None
    text = str(text).strip()
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT].rstrip()
        notes.append(f"{label} clipped to {MAX_TEXT} characters")
    for m in _NUMBER.findall(text):
        try:
            cited = float(m.replace("$", "").replace(",", ""))
        except ValueError:
            continue
        if not _number_in_input(cited, numbers):
            notes.append(f"{label} dropped: number {m} is not in the input")
            return None
    return text


def validate_decision(parsed: dict, payload: dict, sizes: dict | None) -> ValidationResult:
    """Turn the model's JSON into a ``PersonaDecision`` or say why it cannot be trusted.

    ``sizes`` is the person's conviction -> percent table (``me.sizes``); without one the
    archetype's normal size is unknown and the decision is HOLD-sized (the ledger caps anyway).
    """
    errors: list[str] = []
    notes: list[str] = []
    numbers = input_numbers(payload)

    action = str(parsed.get("action", "HOLD") or "HOLD").strip().upper()
    if action not in OrderSide.__members__:
        errors.append(f"unknown action {action!r}")
        action = "HOLD"
    read = str(parsed.get("read", "") or "").strip().lower()
    if read not in READS:
        errors.append(f"read must be one of {READS}, got {read!r}")
        read = None
    conviction = str(parsed.get("conviction", "light") or "light").strip().lower()
    if conviction not in CONVICTIONS:
        notes.append(f"conviction {conviction!r} read as light")
        conviction = "light"
    if action == "HOLD":
        conviction = "light"

    evidence, ev_errors = check_evidence(parsed.get("evidence") or [], payload)
    errors += ev_errors

    size = 0.0
    if action != "HOLD":
        table = (sizes or {}).get("buy" if action == "BUY" else "sell") or {}
        size = float(table.get(conviction, 0.0) or 0.0)
        if size <= 0:
            notes.append("no size table for this person; the order is HOLD-sized")

    standing: list[StandingOrder] = []
    for raw in parsed.get("standing_orders") or []:
        try:
            kind = str(raw.get("kind", "")).strip().lower()
            pct = float(raw.get("pct"))
            sell_pct = float(raw.get("sell_pct", 100.0) or 100.0)
            if kind == "stop":
                pct = -abs(pct)
            elif kind == "target":
                pct = abs(pct)
            else:
                raise ValueError(kind)
            standing.append(StandingOrder(kind=kind, pct=pct, sell_pct=min(100.0, max(1.0, sell_pct))))
        except Exception:  # noqa: BLE001 - a bad standing order is dropped, not fatal
            notes.append(f"standing order dropped: {str(raw)[:60]}")

    friends = set(((payload.get("me") or {}).get("friends") or {}).keys())
    dms: list[DirectMessage] = []
    for raw in parsed.get("dms") or []:
        if not isinstance(raw, dict):
            continue
        to = str(raw.get("to", "")).strip()
        if to not in friends:
            notes.append(f"dm to {to or '?'} dropped: not a friend")
            continue
        text = _ground_text(raw.get("text"), numbers, f"dm to {to}", notes)
        if text:
            dms.append(DirectMessage(to=to, text=text))
    post = _ground_text(parsed.get("post"), numbers, "post", notes)

    journal = str(parsed.get("journal", "") or "").strip()[:600]
    read_note = str(parsed.get("read_note", "") or "").strip()[:300]
    decision = PersonaDecision(
        trigger=JUDGEMENT_TRIGGER,
        action=OrderSide(action),
        size_pct=max(0.0, min(100.0, size)),
        confidence={"light": 0.4, "normal": 0.6, "heavy": 0.8}[conviction] if action != "HOLD" else 0.5,
        journal=journal,
        read=read,
        read_note=read_note,
        conviction=conviction,
        evidence=evidence,
        grounding_ok=not errors,
        standing_orders=standing,
        post=post,
        dms=dms,
        prompt_version="019",
    )
    return ValidationResult(decision=decision, errors=errors, notes=notes)


def ungrounded_hold(reason: str) -> PersonaDecision:
    """The flagged HOLD a person is recorded as when their evidence could not be checked."""
    return PersonaDecision(
        trigger=JUDGEMENT_TRIGGER, action=OrderSide.HOLD, size_pct=0.0, confidence=0.0, journal="",
        is_fallback=True, fallback_reason=("ungrounded: " + reason)[:200], grounding_ok=False,
        prompt_version="019",
    )


__all__ = [
    "MAX_EVIDENCE",
    "MAX_TEXT",
    "MIN_QUOTE_CHARS",
    "ValidationResult",
    "check_evidence",
    "input_numbers",
    "ungrounded_hold",
    "validate_decision",
]
