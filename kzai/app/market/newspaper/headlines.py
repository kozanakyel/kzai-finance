"""Front-page headlines: a headline and a one-sentence deck for each section of a stored paper.

Presentation only. The step runs after the paper is stored and reads nothing but the stored
section text: no search, no new facts. Nobody in the crowd ever reads a headline written here
(a "headlines" reader still gets the section's first sentence, ``app/crowd/inputs.py``), so the
day's run has the same inputs with or without this step.

One cheap model call per paper: the global edition once a day, then each coin desk. The code
checks every answer against its section: lengths, one sentence in the deck, every number and
every capitalised name present in the section text. A section that fails gets ``None`` and a
warning; so does an empty section. Rows are append-only and carry the paper's own
``generated_at``, so a re-created paper never shows the headlines of the one it replaced.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel
from pydantic_ai import Agent, PromptedOutput

from app.config.pricing import usage_cost
from app.infra.llm.enums import ClaudeModelEnums
from app.infra.llm.persona_agent import persona_model
from app.infra.services.tracing import report_generation, traceable
from app.market.models import DailyNewspaper, NewspaperHeadline

logger = logging.getLogger(__name__)

HEADLINE_MODEL_KEY = f"anthropic:{ClaudeModelEnums.HAIKU_5_5.value}"
PROMPT_VERSION = "headlines-1"
HEADLINE_MAX = 90
DECK_MAX = 200
# The request asked for a timeout: past it the paper publishes without headlines.
STEP_TIMEOUT_S = 180.0

HEADLINE_PROMPT = f"""You are the front-page editor of a daily newspaper read by people who trade and invest.
You receive the sections of today's paper as JSON: section id -> the section's text.
For every section write a headline and a deck.

- headline: newspaper style, sentence case (capitalise only the first word and proper names),
  at most {HEADLINE_MAX} characters, no full stop at the end.
- deck: one sentence under the headline, at most {DECK_MAX} characters, ending with a full stop.

RULES
- Use only what the section says. Add no fact, number, name, cause, forecast or opinion it does not state.
- The headline carries the section's most important story; the deck adds the next fact or its context.
- Copy every number exactly as the section writes it (same digits and unit), or leave the number out.
- Write people, companies, countries, coins and institutions exactly as the section names them.
- English only. Answer with the JSON object only:
  {{"sections": [{{"section": "<section id>", "headline": "...", "deck": "..."}}]}}
  with one entry for every section you receive."""


class _Line(BaseModel):
    section: str
    headline: str
    deck: str | None = None


class _Answer(BaseModel):
    sections: list[_Line]


# ── the check ────────────────────────────────────────────────────────────────

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9&'’.\-]*")
_ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "st", "vs", "etc", "approx", "inc", "corp", "ltd", "jan", "feb", "mar",
                  "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "no", "fig", "est"}


def _norm_number(raw: str) -> str:
    n = raw.replace(",", "")
    if "." in n:
        n = n.rstrip("0").rstrip(".")
    return n


def numbers_in(text: str) -> set[str]:
    return {_norm_number(m) for m in _NUMBER.findall(text or "")}


def _names(line: str) -> list[str]:
    """Capitalised words that do not start the line or follow a colon: the proper names."""
    out: list[str] = []
    start = True
    for m in _WORD.finditer(line):
        word = m.group(0)
        before = line[:m.start()].rstrip()
        if start or before.endswith(":"):
            start = False
            continue
        if word[0].isupper():
            for part in word.split("-"):
                part = re.sub(r"['’]s$", "", part).rstrip(".’'")
                if part and part[0].isupper():
                    out.append(part)
    return out


def _in_text(name: str, text: str) -> bool:
    return re.search(rf"(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])", text, re.IGNORECASE) is not None


def _one_sentence(deck: str) -> bool:
    for m in re.finditer(r"[.!?]\s+(?=[A-Z])", deck):
        word = deck[:m.start()].rsplit(None, 1)[-1] if deck[:m.start()].strip() else ""
        if re.fullmatch(r"(?:[A-Za-z]\.)*[A-Za-z]", word) or word.lower() in _ABBREVIATIONS:
            continue
        return False
    return True


def check(text: str, headline: str | None, deck: str | None) -> list[str]:
    """What is wrong with a headline and deck for this section text; empty = faithful."""
    problems: list[str] = []
    headline = (headline or "").strip()
    deck = (deck or "").strip() or None
    if not headline:
        return ["empty headline"]
    if "\n" in headline:
        problems.append("headline has a line break")
    if len(headline) > HEADLINE_MAX:
        problems.append(f"headline is {len(headline)} chars (max {HEADLINE_MAX})")
    if deck is not None:
        if len(deck) > DECK_MAX:
            problems.append(f"deck is {len(deck)} chars (max {DECK_MAX})")
        if not _one_sentence(deck):
            problems.append("deck is more than one sentence")
    source_numbers = numbers_in(text)
    for label, line in (("headline", headline), ("deck", deck or "")):
        missing_numbers = sorted(numbers_in(line) - source_numbers)
        if missing_numbers:
            problems.append(f"{label} numbers not in the section: {', '.join(missing_numbers)}")
        missing_names = sorted({n for n in _names(line) if not _in_text(n, text)})
        if missing_names:
            problems.append(f"{label} names not in the section: {', '.join(missing_names)}")
    return problems


# ── one paper ────────────────────────────────────────────────────────────────

@dataclass
class HeadlineBatch:
    rows: list[NewspaperHeadline]
    cost_usd: float = 0.0
    warnings: list[str] = field(default_factory=list)


def _rows(edition: str, paper: DailyNewspaper, lines: dict[str, tuple[str | None, str | None, str | None]],
          model: str, cost: float, source: str, now: datetime) -> list[NewspaperHeadline]:
    share = cost / len(lines) if lines else 0.0
    return [NewspaperHeadline(symbol=edition, paper_date=paper.date, section=section, headline=h, deck=d, warning=w,
                              paper_generated_at=paper.generated_at, model=model, prompt_version=PROMPT_VERSION,
                              cost_usd=share, source=source, generated_at=now)
            for section, (h, d, w) in lines.items()]


def failed_rows(edition: str, paper: DailyNewspaper, reason: str, source: str, now: datetime) -> list[NewspaperHeadline]:
    """Every section null with the reason: the paper publishes without headlines."""
    return _rows(edition, paper, {s: (None, None, reason) for s in paper.digest}, "", 0.0, source, now)


@traceable(run_type="llm", name="newspaper_headlines",
           process_inputs=lambda i: {"edition": i.get("edition"), "day": str(getattr(i.get("paper"), "date", "")),
                                     "sections": sorted(k for k, v in (getattr(i.get("paper"), "digest", {}) or {}).items() if v)},
           process_outputs=lambda b: {r.section: {"headline": r.headline, "deck": r.deck, "warning": r.warning} for r in b.rows})
async def write_headlines(edition: str, paper: DailyNewspaper, source: str = "daily_run", model: Any = None,
                          now: datetime | None = None) -> HeadlineBatch:
    """One model call for the paper's non-empty sections; every section gets a row."""
    now = now or datetime.utcnow()
    texts = {k: v.strip() for k, v in paper.digest.items() if v and v.strip()}
    lines: dict[str, tuple[str | None, str | None, str | None]] = {
        k: (None, None, "empty section") for k in paper.digest if k not in texts}
    if not texts:
        return HeadlineBatch(_rows(edition, paper, lines, "", 0.0, source, now))
    agent = Agent(model or persona_model(HEADLINE_MODEL_KEY), output_type=PromptedOutput(_Answer),
                  system_prompt=HEADLINE_PROMPT,
                  model_settings={"anthropic_effort": "low", "anthropic_cache_instructions": "5m", "max_tokens": 16_000})
    result = await agent.run(json.dumps(texts, ensure_ascii=False))
    usage = result.usage
    answered = getattr(result.response, "model_name", None) or ""
    provider = (getattr(result.response, "provider_name", None) or "anthropic").lower()
    key = f"{'deepseek' if 'deepseek' in provider else provider}:{answered}" if answered else HEADLINE_MODEL_KEY
    cost = usage_cost(key, {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
                            "cache_read_tokens": usage.cache_read_tokens, "cache_write_tokens": usage.cache_write_tokens})
    report_generation(key.split(":", 1)[1], {"input": int(usage.input_tokens or 0), "output": int(usage.output_tokens or 0),
                                              "cache_read": int(usage.cache_read_tokens or 0),
                                              "cache_write": int(usage.cache_write_tokens or 0)}, cost)
    answers = {line.section: line for line in result.output.sections}
    warnings: list[str] = []
    for section, text in texts.items():
        line = answers.get(section)
        if line is None:
            lines[section] = (None, None, "no headline in the answer")
        else:
            problems = check(text, line.headline, line.deck)
            if problems:
                lines[section] = (None, None, "; ".join(problems))
            else:
                lines[section] = (line.headline.strip(), (line.deck or "").strip() or None, None)
        if lines[section][2]:
            warnings.append(f"{edition}/{section}: {lines[section][2]}")
    for w in warnings:
        logger.warning("headlines %s %s - %s", edition, paper.date, w)
    return HeadlineBatch(_rows(edition, paper, lines, key, cost, source, now), cost, warnings)


async def headline_edition(store, edition: str, day: date, source: str = "daily_run", write: bool = True,
                           model: Any = None) -> tuple[str, HeadlineBatch | None]:
    """Headlines for one stored edition (``GLOBAL`` or a coin's desk). Never raises.

    ``no_paper`` when nothing is stored, ``skipped`` when this paper already has headlines,
    ``failed`` when the call failed or timed out (null rows with the reason are stored),
    ``ok`` otherwise. ``write=False`` is the dry run: nothing is stored."""
    try:
        papers = await store.fetch_newspapers(edition, day, day, editions=False)
    except Exception as exc:  # noqa: BLE001
        logger.warning("headlines %s %s - could not read the paper: %r", edition, day, exc)
        return "failed", None
    if not papers:
        return "no_paper", None
    paper = papers[-1]
    if write:
        try:
            stored = await store.fetch_newspaper_headlines(edition, day)
        except Exception as exc:  # noqa: BLE001
            logger.warning("headlines %s %s - could not read stored headlines: %r", edition, day, exc)
            return "failed", None
        if any(r.symbol == edition for r in stored):
            return "skipped", None
    status = "ok"
    try:
        batch = await asyncio.wait_for(write_headlines(edition, paper, source, model), STEP_TIMEOUT_S)
    except Exception as exc:  # noqa: BLE001 - timeouts included; the paper publishes without headlines
        reason = f"headline step failed: {type(exc).__name__}: {exc}"
        logger.warning("headlines %s %s - %s", edition, day, reason)
        batch = HeadlineBatch(failed_rows(edition, paper, reason, source, datetime.utcnow()), 0.0, [reason])
        status = "failed"
    if write:
        try:
            await store.append_newspaper_headlines(batch.rows)
        except Exception as exc:  # noqa: BLE001
            logger.warning("headlines %s %s - could not store: %r", edition, day, exc)
            return "failed", batch
    return status, batch


__all__ = [
    "DECK_MAX", "HEADLINE_MAX", "HEADLINE_MODEL_KEY", "HEADLINE_PROMPT", "PROMPT_VERSION", "STEP_TIMEOUT_S",
    "HeadlineBatch", "check", "failed_rows", "headline_edition", "numbers_in", "write_headlines",
]
