"""The weekly letter's output checks. Plain code: every figure is in the evidence it cites, every quote is word
for word, no simulated person is named, the sceptic has seen the finding, and the letter keeps to its shape's size."""
from __future__ import annotations

import re
from typing import Any

from pydantic_ai import ModelRetry, RunContext

from app.agents.guards.lead import backstage_problems, page_problems
from app.agents.letter.types import SHAPES, LetterOutput, assemble
from app.documents.render import cited, words
from app.evidence.figures import unheld
from app.kzai.temperaments import has_persona_code, scrub
from app.runtime.state import RunState


def _texts(output: LetterOutput) -> list[tuple[str, str]]:
    """Every text a reader sees, with where it stands."""
    texts = [("the title", output.title), ("the dek", output.dek), ("market scene", output.market_scene or "")]
    for i, p in enumerate(output.parts, 1):
        texts += [(f"part {i}'s heading", p.heading), *((f"part {i}, paragraph {j}", t) for j, t in enumerate(p.paragraphs, 1))]
        if p.quote:
            texts.append((f"part {i}'s quote line", p.quote.who))
    if output.paper:
        texts += [("the paper note", output.paper.found), ("the paper note", output.paper.beside_ours)]
    texts += [("last_check", output.last_check or ""), *((f"watch {i}", w) for i, w in enumerate(output.watch, 1))]
    return [(where, t) for where, t in texts if t]


def letter_words(output: LetterOutput) -> int:
    body = [output.dek, output.market_scene or "", *(t for p in output.parts for t in [*p.paragraphs, p.quote.words if p.quote else ""]),
            *([output.paper.found, output.paper.beside_ours] if output.paper else []), output.last_check or "", *output.watch]
    return sum(words(t) for t in body)


def _plain(text: str) -> str:
    return re.sub(r"\W+", " ", text.replace("’", "'").lower()).strip()


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        value = list(value.values())
    return [s for v in value for s in _strings(v)] if isinstance(value, (list, tuple)) else []


def figure_problems(state: RunState, output: LetterOutput) -> list[str]:
    """Figures that no cited row holds. A text that cites nothing (a heading, the title) is held to all the letter cites."""
    everywhere = list(dict.fromkeys(k for _, t in _texts(output) for k in cited(t)))
    problems = []
    for where, text in _texts(output):
        keys = cited(text) or everywhere
        rows = [state.log.get(k) for k in keys]
        loose = unheld(text, [r.data for r in rows if r is not None])
        if loose:
            problems.append(f"{where}: {', '.join(loose)} is not in {', '.join(keys) if cited(text) else 'any row the letter cites'}; "
                            "query the exact figure and cite it, or take it out")
    for k in output.market:
        rows = [state.log.get(e) for e in k.evidence]
        loose = unheld(k.value, [r.data for r in rows if r is not None]) + unheld(k.note or "", [r.data for r in rows if r is not None])
        if loose:
            problems.append(f"market number {k.value} ({k.label}): {', '.join(loose)} is not in {', '.join(k.evidence)}")
    return problems


def quote_problems(state: RunState, output: LetterOutput) -> list[str]:
    problems = []
    for i, p in enumerate(output.parts, 1):
        if p.quote is None:
            continue
        row = state.log.get(p.quote.evidence)
        said = [_plain(scrub(s) or "") for s in _strings(row.data)] if row else []
        pieces = [_plain(x) for x in re.split(r"\.\.\.|…", p.quote.words) if _plain(x)]
        if not any(all(x in s for x in pieces) for s in said):
            problems.append(f"part {i}'s quote is not word for word in {p.quote.evidence}; copy it exactly or drop it")
    return problems


def repeat_problems(state: RunState, output: LetterOutput) -> list[str]:
    """Revisit a topic only with a new finding."""
    problems = []
    for prior in state.earlier_letters[:2]:
        if prior.get("finding") and _plain(output.finding) == _plain(prior["finding"]):
            problems.append("the same finding ran in the last two weeks; test a new claim")
    return problems


def letter_problems(state: RunState, output: LetterOutput) -> list[str]:
    """What must be fixed before the letter can be printed."""
    problems: list[str] = []
    rule = SHAPES[output.shape]
    if not state.challenges:
        problems.append("call challenge with your finding first")
    elif state.challenges[-1]["verdict"] == "fails" and output.shape != "one_page":
        problems.append("the sceptic's last verdict is 'fails': write another finding that held, or the week on one page")
    elif state.challenges[-1].get("finding") and state.challenges[-1]["verdict"] != "fails":
        last = state.challenges[-1]
        accepted = [last.get("fair_wording")]
        if last["verdict"] == "holds":
            accepted.append(last["finding"])
        if not any(_plain(output.finding) == _plain(t) for t in accepted if t):
            problems.append("use the sceptic's fair_wording as finding or challenge the revised claim")
    if output.shape != "one_page":
        if not cited(output.market_scene or ""):
            problems.append("give the market scene a dated, cited observation")
        if len(output.watch) < 2:
            problems.append("give two measurable follow-up questions")
    n = letter_words(output)
    if not rule.words[0] * 0.9 <= n <= rule.words[1] * 1.05:
        problems.append(f"the letter has {n} words; {output.shape} has {rule.words[0]} to {rule.words[1]}")
    placed = [output.hero, *(c for p in output.parts for c in p.pictures)]
    if len(set(placed)) < len(placed):
        problems.append("a picture is placed twice; keep the hero out of the parts")
    if not rule.pictures[0] <= len(placed) <= rule.pictures[1]:
        problems.append(f"{len(placed)} pictures placed; {output.shape} has {rule.pictures[0]} to {rule.pictures[1]}")
    if output.hero not in state.charts:
        problems.append(f"hero {output.hero} was not drawn in this run")
    shown = [*_texts(output), *((f"picture {c}", f"{state.charts[c].title} {state.charts[c].reading}") for c in placed if c in state.charts)]
    for where, text in shown:
        if re.search(r"\b(sold (?:them |everyone |him |her )?out|exits?|closed (?:their|the|his|her) positions?|liquidated their holdings)\b", text, re.I):
            problems.append(f"{where}: report sales, not exits. A sale may be partial")
        if re.search(r"\b(copied|copying|copycats?|the followers?|the copied trader|this is herding|made them buy)\b", text, re.I):
            problems.append(f"{where}: describe the timing or journal reference without inferring imitation")
    problems += [f"{where} names a simulated person by code; say the temperament" for where, t in shown if has_persona_code(t)]
    problems += [f"{where} uses a dash as an aside; write two sentences" for where, t in shown if re.search(r"\s[—–]\s|—", t)]
    if output.paper and not any((r := state.log.get(k)) is not None and r.kind == "papers.read" for k in cited(output.paper.found)):
        problems.append("the paper note cites no paper read in this run with read_paper; read it or drop the note")
    problems += repeat_problems(state, output) + figure_problems(state, output) + quote_problems(state, output)
    publication = assemble(output)
    return list(dict.fromkeys([*problems, *page_problems(publication, state), *backstage_problems(publication)]))


def repeat_notes(state: RunState, output: LetterOutput) -> list[str]:
    notes = []
    if any(e.get("behaviour") == output.behaviour for e in state.earlier_letters[:2]):
        notes.append("Recurring behaviour: check what changed since the earlier finding.")
    if state.earlier_letters and state.earlier_letters[0].get("shape") == output.shape:
        notes.append("Same shape as last week: compare the lead pictures.")
    return notes


def soft_notes(state: RunState, output: LetterOutput) -> list[str]:
    """What the owner should know in the draft mail."""
    last = state.challenges[-1] if state.challenges else {}
    return repeat_notes(state, output) + [f"shape {output.shape}; behaviour {output.behaviour}; mechanism {output.mechanism}; {letter_words(output)} words",
            f"the sceptic: {last.get('verdict')}. {last.get('dull_explanation', '')}"[:500]]


def holds(agent: Any, ctx: RunContext[RunState], output: LetterOutput) -> LetterOutput:
    """The guard of agents/letter/agent.yaml."""
    problems = letter_problems(ctx.deps, output)
    if problems:
        raise ModelRetry("The letter cannot be printed yet. Fix every point and return the whole letter again:\n- " + "\n- ".join(problems))
    return output
