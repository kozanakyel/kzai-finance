"""The main agent's output checks: what must hold before a piece can be printed.

Hard problems send the agent back (ModelRetry) with the list; soft notes go to the owner in the
draft mail. Plain functions, no model and no I/O: every citation and chart id is held to the run.
"""
from __future__ import annotations

import re
from typing import Any

from pydantic_ai import ModelRetry, RunContext

from app.agents.lead.types import TIER_RULES, LeadOutput, assemble
from app.documents.types import Publication
from app.evidence.log import cited_ids
from app.runtime.state import RunState


def _basic_problems(publication: Publication, state: RunState) -> list[str]:
    """Citations and chart ids that name nothing in this run (the page's own check adds more)."""
    texts = [publication.answer or "", *[p for s in publication.sections for p in s.paragraphs]]
    problems = [f"E{n} is cited but is not an evidence id of this run" for t in texts for n in cited_ids(t) if not state.log.has(n)]
    problems += [f"chart {cid} is placed but was never drawn" for s in publication.sections for cid in s.charts if cid not in state.charts]
    problems += [f"key number {k.value!r} cites {e}, which is not in this run" for k in publication.key_numbers
                 for e in k.evidence if not state.log.has(e)]
    return problems


BACKSTAGE = re.compile(r"\b(token[- ]limit|output limit|the editor(?:'s)? (?:round|tool|check)|editor tool|tool (?:failed|call|error)"
                       r"|the owner should|desks? (?:failed|could not|returned)|writers? (?:failed|could not)"
                       r"|(?:spending|run's) (?:budget|cap))\b",
                       re.IGNORECASE)


def backstage_problems(publication: Publication) -> list[str]:
    """Sentences about how the piece was made (tools, errors, the editor, the budget): never for readers."""
    texts = [("title", publication.title), ("dek", publication.dek), ("market scene", publication.market_scene or ""), ("answer", publication.answer or "")]
    texts += [(s.id, p) for s in publication.sections for p in [s.title, *s.paragraphs]]
    return [f"{where} talks about how the piece was made ({m.group(0)!r}); take that out: failures reach the owner "
            f"in the draft mail by themselves" for where, text in texts if (m := BACKSTAGE.search(text))]


def page_problems(publication: Publication, state: RunState) -> list[str]:
    try:
        from app.documents.render import find_problems
    except ImportError:
        return _basic_problems(publication, state)
    return list(find_problems(publication, state))


def check_output(state: RunState, output: LeadOutput) -> tuple[list[str], list[str]]:
    """Hard problems (the agent fixes them) and soft notes (the owner reads them in the draft mail)."""
    hard: list[str] = []
    soft: list[str] = []
    if state.tier is None:
        return ["Call assess before returning a piece."], soft
    if output.tier != state.tier:
        hard.append(f"The piece is {output.tier} but you assessed {state.tier}; call assess again if you changed your mind.")
    rule = TIER_RULES[state.tier]
    publication, missing = assemble(output, state.sections)
    if missing:
        hard.append(f"section_order names sections that do not exist: {', '.join(missing)}")
    words = sum(len(p.split()) for s in publication.sections for p in s.paragraphs)
    if state.tier == "short_answer":
        answer_words = len((output.answer or "").split())
        if not output.answer:
            hard.append("A short answer needs its text in `answer`.")
        elif answer_words > rule.words[1]:
            hard.append(f"The answer has {answer_words} words; a short answer has at most {rule.words[1]}.")
        if publication.sections:
            hard.append("A short answer has no sections; put everything in `answer`.")
    elif state.tier == "short_analysis":
        if not rule.sections[0] <= len(publication.sections) <= rule.sections[1]:
            hard.append(f"A short analysis has {rule.sections[0]} to {rule.sections[1]} sections; this has {len(publication.sections)}.")
        if words > rule.words[1] * 1.25:
            hard.append(f"A short analysis is at most about {rule.words[1]} words; this has {words}.")
    else:
        written = [s for s in publication.sections if s.id in state.sections]
        if len(written) < rule.sections[0]:
            hard.append(f"{state.tier} needs at least {rule.sections[0]} written sections; section_order places {len(written)}.")
        if state.sections and state.edit_rounds == 0:
            hard.append("Run the editor round first: call edit with your title and dek, then fix what it finds with "
                        "rewrite_section or in your own parts.")
        if not rule.words[0] <= words <= rule.words[1]:
            soft.append(f"length {words} words, outside {rule.words[0]}-{rule.words[1]}")
    placed = {cid for s in publication.sections for cid in s.charts}
    if not rule.charts[0] <= len(placed) <= max(rule.charts[1], 0):
        soft.append(f"{len(placed)} charts placed, outside {rule.charts[0]}-{rule.charts[1]}")
    hard += page_problems(publication, state)
    hard += backstage_problems(publication)
    return hard, soft


def printable(agent: Any, ctx: RunContext[RunState], output: LeadOutput) -> LeadOutput:
    """The guard of agents/lead/agent.yaml: every hard problem fixed before the piece is returned."""
    hard, _ = check_output(ctx.deps, output)
    if hard:
        raise ModelRetry("The piece cannot be printed yet. Fix every point and return the whole piece again:\n- "
                         + "\n- ".join(hard))
    return output
