"""The weekly letter's output checks. Plain code: every figure is in the evidence it cites, every quote is word
for word, no simulated person is named, the sceptic has seen the finding, and a week the press gave one story is told through that story."""
from __future__ import annotations

import json
import re
from datetime import timedelta
from typing import Any

from pydantic_ai import ModelRetry, RunContext

from app.agents.guards.lead import backstage_problems, page_problems
from app.agents.letter.types import SHAPES, LetterOutput, assemble
from app.documents.render import cited
from app.evidence.figures import unheld
from app.kzai.temperaments import has_persona_code, scrub
from app.runtime.state import RunState


def _texts(output: LetterOutput) -> list[tuple[str, str]]:
    """Every text a reader sees, with where it stands."""
    texts = [("the title", output.title), ("the dek", output.dek), ("market scene", output.market_scene or ""),
             *((f"summary line {i}", s) for i, s in enumerate(output.summary, 1)), *((f"event {i}", e.what) for i, e in enumerate(output.events, 1))]
    for i, p in enumerate(output.parts, 1):
        texts += [(f"part {i}'s heading", p.heading), *((f"part {i}, paragraph {j}", t) for j, t in enumerate(p.paragraphs, 1))]
        if p.quote:
            texts.append((f"part {i}'s quote line", p.quote.who))
    if output.paper:
        texts += [("the paper note", output.paper.found), ("the paper note", output.paper.beside_ours)]
    texts += [("last_check", output.last_check or ""), *((f"watch {i}", w) for i, w in enumerate(output.watch, 1))]
    return [(where, t) for where, t in texts if t]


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
    """Two weeks in a row are not about the same behaviour, unless the press gave this week one dominant story."""
    problems = []
    last = state.earlier_letters[0] if state.earlier_letters else {}
    week_before = str(state.window_start - timedelta(days=1)) if state.window_start else None
    if (last.get("behaviour") == output.behaviour and last.get("week_end") == week_before and output.shape != "one_page"
            and not dominant_story(state)):
        problems.append(f"last week's letter was also about {output.behaviour}; take another finding and challenge it")
    for prior in state.earlier_letters[:2]:
        if prior.get("finding") and _plain(output.finding) == _plain(prior["finding"]):
            problems.append("the same finding ran in the last two weeks; test a new claim")
    return problems


def dominant_story(state: RunState) -> list[str]:
    """The words of the story that led the week's press; empty in a week without one."""
    data = state.story.data if state.story else {}
    return list(data["themes"][0]["words"]) if data.get("level") == "dominant" and data.get("themes") else []


def _told(words_: list[str], text: str) -> set[str]:
    """Which of the story's words a text uses, in any form of a longer word ("encryption", "encrypted")."""
    return {w for w in words_ if re.search(rf"\b{re.escape(w[:7] if len(w) > 7 else w)}" + ("" if len(w) > 4 else r"\b"), text.lower())}


def story_problems(state: RunState, output: LetterOutput) -> list[str]:
    """A week the press gave one story is told through it: the title and the dek name it and a part follows it."""
    story = dominant_story(state)
    if not story:
        return []
    problems, names = [], ", ".join(story)
    if not _told(story, output.title) or len(_told(story, f"{output.title} {output.dek}")) < 2:
        problems.append(f"one story led the week's press ({names}); name it in the title and the dek in those words")
    body = [" ".join([p.heading, *p.paragraphs]) for p in output.parts]
    if not any(len(_told(story, t)) >= 2 for t in body):
        problems.append(f"no part tells the week's main story ({names}): what was reported, how the crowd read it, what it did, what the price did")
    return problems


def event_problems(state: RunState, output: LetterOutput) -> list[str]:
    problems = []
    for i, e in enumerate(output.events, 1):
        row = state.log.get(e.evidence.strip("[]"))
        if not str(state.window_start) <= e.date <= str(state.window_end):
            problems.append(f"event {i} is dated {e.date}, outside the week")
        elif row is None or not row.kind.startswith("news.") or e.date not in json.dumps(row.data, default=str):
            problems.append(f"event {i}: {e.evidence} holds no headline of {e.date}; cite a row of press with its date or a press_headlines result")
    return problems


def letter_problems(state: RunState, output: LetterOutput) -> list[str]:
    """What must be fixed before the letter can be printed."""
    problems: list[str] = []
    rule = SHAPES[output.shape]
    if output.title.rstrip().endswith("?"):
        problems.append("the title is a question; state what was found")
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
    problems += story_problems(state, output) + event_problems(state, output)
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
    press = state.story.data if state.story else {}
    lead = (press.get("themes") or [{}])[0]
    return repeat_notes(state, output) + [f"the press's week: {press.get('level', 'not read')}; largest story {', '.join(lead.get('words', [])[:5])} "
                                          f"in {lead.get('titles')} of {press.get('n_titles')} headlines",
            f"shape {output.shape}; behaviour {output.behaviour}; mechanism {output.mechanism}",
            f"the sceptic: {last.get('verdict')}. {last.get('dull_explanation', '')}"[:500]]


def holds(agent: Any, ctx: RunContext[RunState], output: LetterOutput) -> LetterOutput:
    """The guard of agents/letter/agent.yaml."""
    problems = letter_problems(ctx.deps, output)
    if problems:
        raise ModelRetry("The letter cannot be printed yet. Fix every point and return the whole letter again:\n- " + "\n- ".join(problems))
    return output
