"""The gate on the main agent's output. A draft that fails goes back to the agent (ModelRetry).

Checks, all in code:
- every section is filled and has the number of items the template has room for
- every figure carries an evidence id, and every id cited exists in this report's evidence
- charts are from the catalogue and were drawn in this run
- every text fits its place on the page (limits from the template)
- no persona code anywhere; dated claims lie in the future
"""
from __future__ import annotations

import re
from datetime import date

from desk.evidence.log import cited_ids, strip_citations
from desk.kzai.temperaments import has_persona_code
from desk.pipeline.state import ReportRun
from desk.report.draft import CHART_CATALOGUE, ReportDraft
from desk.report.limits import COUNTS, FIELDS_WITH_CITATIONS, MAX_FINDING_EVIDENCE, MAX_SOURCES, limit_for

_DIGIT = re.compile(r"\d")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def _id(text: str) -> int | None:
    match = re.fullmatch(r"\[?E(\d+)\]?", text.strip())
    return int(match.group(1)) if match else None


def page_cited(draft: ReportDraft, run: ReportRun) -> set[int]:
    """Evidence the page cites by itself: the market strip of the focus day, the charts, the
    traces, the similar days and the macro strip."""
    names = ["traces", "similar_days", "fear_greed", "macro"]
    if run.plan is not None:
        names.append(f"kzai_day:{run.plan.focus_day}")
    ids = {run.pack[name].id for name in names if name in run.pack}
    for kind in ["price_verdicts", *[slot.chart for slot in draft.crowd_charts]]:
        if kind in run.charts:
            ids.add(run.charts[kind][1].id)
    return ids


def check_draft(draft: ReportDraft, run: ReportRun) -> list[str]:
    """Everything wrong with a draft, each as one instruction the agent can act on."""
    problems: list[str] = []
    if run.plan is None:
        return ["Call collect with a ReportPlan before writing: nothing has been collected yet."]

    # Every section filled, with the template's item counts.
    texts = draft.texts()
    for name, text in texts.items():
        if name != "reframed_note" and not text.strip():
            problems.append(f"{name} is empty.")
    for name, count in COUNTS.items():
        if len(getattr(draft, name)) != count:
            problems.append(f"{name} must have exactly {count} items, it has {len(getattr(draft, name))}.")
    if not 1 <= len(draft.claims) <= 3:
        problems.append("claims must have one to three dated claims.")
    if run.classification.reframed and not (draft.reframed_note or "").strip():
        problems.append("The question asked for advice and was reframed: write reframed_note.")

    # Length limits come from the template.
    for name, text in texts.items():
        limit = limit_for(name)
        length = len(strip_citations(text))
        if limit and length > limit:
            problems.append(f"{name} is {length} characters, the page has room for {limit}.")

    # Evidence: every id exists; every figure carries one.
    cited: set[int] = set()
    for name, text in texts.items():
        ids = cited_ids(text)
        if ids and name not in FIELDS_WITH_CITATIONS:
            problems.append(f"{name} cannot show [E..] markers; put the evidence in a field that can.")
        cited.update(ids)
    for name in FIELDS_WITH_CITATIONS:
        for sentence in _SENTENCE.split(texts[name]):
            if _DIGIT.search(strip_citations(sentence)) and not cited_ids(sentence):
                problems.append(f"{name}: this sentence has a figure but no [E..] marker: \"{sentence.strip()}\"")
    for i, finding in enumerate(draft.findings, 1):
        ids = [_id(e) for e in finding.evidence]
        if not ids or None in ids:
            problems.append(f"findings[{i}].evidence must list evidence ids like E12.")
        if len(ids) > MAX_FINDING_EVIDENCE:
            problems.append(f"findings[{i}].evidence takes at most {MAX_FINDING_EVIDENCE} ids.")
        cited.update(e for e in ids if e is not None)
    for i, item in enumerate(draft.news, 1):
        evidence_id = _id(item.evidence)
        if evidence_id is None:
            problems.append(f"news[{i}].evidence must be one evidence id like E12.")
        else:
            cited.add(evidence_id)
        if item.published > run.today:
            problems.append(f"news[{i}].published is in the future.")
    unknown = sorted(e for e in cited if not run.log.has(e))
    if unknown:
        problems.append("These evidence ids do not exist in this report: " + ", ".join(f"E{e}" for e in unknown)
                        + ". Cite only ids a tool returned in this run.")
    total = cited | page_cited(draft, run)
    if len(total) > MAX_SOURCES:
        problems.append(f"The report would list {len(total)} different sources; the sources block holds {MAX_SOURCES}. "
                        f"Cite {len(total) - MAX_SOURCES} fewer different evidence ids.")

    # Charts only from the catalogue, and drawn in this run.
    kinds = [slot.chart for slot in draft.crowd_charts]
    for kind in kinds:
        if kind not in CHART_CATALOGUE:
            problems.append(f"{kind} is not in the chart catalogue.")
        elif kind == "price_verdicts":
            problems.append("price_verdicts is the page-1 chart; crowd_charts takes two of said_vs_did, net_flow, flow_by_temperament.")
        elif kind not in run.charts:
            problems.append(f"The {kind} chart was not drawn in this run; call render_chart first.")
    if len(set(kinds)) != len(kinds):
        problems.append("crowd_charts must be two different charts.")

    # Temperaments only; claims are dated ahead.
    for name, text in texts.items():
        if has_persona_code(text):
            problems.append(f"{name} names a persona code. Reports name temperaments, never one person.")
    for i, claim in enumerate(draft.claims, 1):
        if claim.due_at <= run.today:
            problems.append(f"claims[{i}].due_at must be after today ({run.today}).")
    return problems
