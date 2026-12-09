"""The main agent's tools: assess, ask the desks, brief the writers, edit, prepare the asker's mail.

``assess`` and ``ask_desks`` are always open. ``assess`` loads the skills the chosen size needs from
code (the tier skill, research-craft, documents, kzai-crowd when the crowd is involved, charts when
the tier has charts, the writing tools for reports and the weekly, mail for a short answer). Every
tool checks the run's spending cap first and answers ``budget`` instead of working past it.
"""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any, Literal

from app.agents.desks.pool import merge, report_text
from app.agents.desks.run import run_desk
from app.agents.desks.types import DeskBrief, DeskName, DeskReport
from app.agents.lead.types import TIER_RULES
from app.agents.registry import model_key
from app.agents.skills import TIER_SKILL, WRITING
from app.agents.writing.editor import review
from app.agents.writing.writer import write_section
from app.documents.types import Section, SectionBrief, Tier
from app.infra.llm.pricing import estimate_cost_usd
from app.tools.base import Ctx, failure


def spent_usd(ctx: Ctx) -> float:
    """The run's model spend so far: the sub-agents' runs plus the main agent's own tokens."""
    usage = ctx.usage
    lead = estimate_cost_usd(model_key("lead"), int(usage.input_tokens or 0), int(usage.output_tokens or 0),
                             int(getattr(usage, "cache_read_tokens", 0) or 0), int(getattr(usage, "cache_write_tokens", 0) or 0))
    return round(ctx.deps.cost.model_usd + lead, 4)


def over_budget(ctx: Ctx) -> dict[str, Any] | None:
    spent, cap = spent_usd(ctx), ctx.deps.cost_cap_usd
    if spent >= cap:
        return failure("budget", f"This run has spent ${spent:.2f} of its ${cap:.2f} cap. Stop asking for work: return "
                                 "your piece with what you have and say in it what could not be covered.")
    return None


async def assess(ctx: Ctx, tier: Tier, reasons: str, window_start: str, window_end: str, desks: list[DeskName],
                 in_scope: bool = True, advice_or_forecast: Literal["none", "advice", "forecast"] = "none") -> dict[str, Any]:
    """Your first call, every time: record the size of the answer you chose and why. It opens the skills that
    size needs (the tier skill, research-craft, documents and mail, plus kzai-crowd, charts and the writing
    tools when the size calls for them) and tells you the size's limits.

    tier: short_answer, short_analysis, medium_report, long_report or weekly_issue (a weekly run is always weekly_issue).
    reasons: two or three sentences: the shape of the question, the data it needs, why this size and not the next.
    window_start, window_end: the days the answer covers, YYYY-MM-DD.
    desks: the desks you expect to ask, at most the tier's limit.
    in_scope: false when the question is outside Kirke's subject (then answer briefly that it is, as a short_answer).
    advice_or_forecast: "advice" or "forecast" when the question asks for one; you will answer it as a mirror."""
    state = ctx.deps
    if state.kind == "weekly" and tier != "weekly_issue":
        return failure("assess", "A weekly run is always tier weekly_issue.")
    if state.kind == "answer" and tier == "weekly_issue":
        return failure("assess", "weekly_issue is only for the weekly run; pick one of the four answer sizes.")
    rule = TIER_RULES[tier]
    if len(desks) > rule.max_desks:
        return failure("assess", f"{tier} uses at most {rule.max_desks} desks; you named {len(desks)}. Pick a bigger size or fewer desks.")
    try:
        start, end = date.fromisoformat(window_start), date.fromisoformat(window_end)
    except ValueError as exc:
        return failure("assess", f"dates must be YYYY-MM-DD: {exc}")
    if start > end:
        return failure("assess", "window_start is after window_end")
    if state.kind == "answer":
        state.window_start, state.window_end = start, end
    state.tier = tier
    state.assessment = {"tier": tier, "reasons": reasons, "window_start": str(state.window_start),
                        "window_end": str(state.window_end), "desks": list(desks), "in_scope": in_scope,
                        "advice_or_forecast": advice_or_forecast}
    wanted = [TIER_SKILL[tier], "research-craft", "documents"]
    if "crowd" in desks or state.kind == "weekly":
        wanted.append("kzai-crowd")
    if rule.charts[1] > 0:
        wanted.append("charts")
    if rule.writers:
        wanted.append(WRITING)
    wanted.append("mail")        # every piece ends in a mail: the asker's, or the owner's weekly preview
    loaded = [name for name in wanted if ctx.load_capability(name)]
    return {"ok": True, "tier": tier, "window": f"{state.window_start}..{state.window_end}",
            "limits": {"desks": rule.max_desks, "tool_calls_per_desk": rule.max_tool_calls, "words": list(rule.words),
                       "sections": list(rule.sections), "charts": list(rule.charts), "writers": rule.writers,
                       "desk_rounds": 2, "budget_usd": state.cost_cap_usd},
            "skills_loaded": loaded,
            "next": "Brief the desks with ask_desks, all independent desks in one call."
                    if desks else "Write the answer from what you know of the record; no desk is needed."}


async def ask_desks(ctx: Ctx, briefs: list[DeskBrief]) -> dict[str, Any]:
    """Send complete briefs to desks; they work at the same time and each returns a DeskReport: a reading,
    findings with figures, comparisons, dates and evidence ids, chart ideas and gaps. A desk sees only its
    brief, never the reader's question. One brief per desk per call; at most two rounds in a run (the second
    only to fill a gap the first left). Every finding joins the fact pool the writers and the editor share."""
    state = ctx.deps
    if state.tier is None:
        return failure("ask_desks", "Call assess first.")
    if (blocked := over_budget(ctx)) is not None:
        return blocked
    if state.desk_rounds >= 2:
        return failure("ask_desks", "You have had both desk rounds. Write with the fact pool you have.")
    if not briefs:
        return failure("ask_desks", "Send at least one brief.")
    if len({b.desk for b in briefs}) != len(briefs):
        return failure("ask_desks", "One brief per desk in a call; merge the questions for the same desk.")
    rule = TIER_RULES[state.tier]
    asked_before = set(state.fact_pool)
    if len(asked_before | {b.desk for b in briefs}) > rule.max_desks:
        return failure("ask_desks", f"{state.tier} uses at most {rule.max_desks} desks in all.")
    briefs = [b.model_copy(update={"max_tool_calls": min(b.max_tool_calls, rule.max_tool_calls)}) for b in briefs]
    state.desk_rounds += 1
    results = await asyncio.gather(*(run_desk(state, b) for b in briefs))
    reports: list[DeskReport] = [r for r in results if isinstance(r, DeskReport)]
    failed = [r for r in results if not isinstance(r, DeskReport)]
    for report in reports:
        merge(state, report)
    for miss in failed:
        state.notes.append(f"desk {miss.get('desk')} failed: {miss.get('error')}")
    return {"ok": bool(reports), "round": state.desk_rounds, "reports": [report_text(r) for r in reports],
            "failed": failed, "spent_usd": spent_usd(ctx), "cap_usd": state.cost_cap_usd}


async def write_sections(ctx: Ctx, thesis: str, outline: list[SectionBrief]) -> dict[str, Any]:
    """Brief the Haiku writers: one SectionBrief per section, in reading order (ids s1, s2, ...). They write
    at the same time from the shared fact pool, each with the thesis and the whole outline so nobody repeats a
    neighbour; each sets its own heading and may draw up to two charts. Returns every section's text, the
    charts drawn and the word count. Call it once; fix single sections later with rewrite_section."""
    state = ctx.deps
    if state.tier is None or not TIER_RULES[state.tier].writers:
        return failure("write_sections", "Writers are for medium_report, long_report and weekly_issue; write a short piece yourself.")
    if (blocked := over_budget(ctx)) is not None:
        return blocked
    if not state.fact_pool:
        return failure("write_sections", "The fact pool is empty: ask the desks first.")
    rule = TIER_RULES[state.tier]
    low, high = rule.sections
    if not low <= len(outline) <= high:
        return failure("write_sections", f"{state.tier} has {low} to {high} written sections; the outline has {len(outline)}.")
    ids = [b.id for b in outline]
    if len(set(ids)) != len(ids):
        return failure("write_sections", "Section ids must be unique.")
    state.thesis, state.outline = thesis, list(outline)
    results = await asyncio.gather(*(write_section(state, thesis, outline, b) for b in outline))
    written = [r for r in results if isinstance(r, Section)]
    failed = [r for r in results if not isinstance(r, Section)]
    for section in written:
        state.sections[section.id] = section
    for miss in failed:
        state.notes.append(f"section {miss.get('section')} was not written: {miss.get('error')}")
    words = sum(len(p.split()) for s in state.sections.values() for p in s.paragraphs)
    return {"ok": bool(written), "sections": [s.model_dump(mode="json") for s in written], "failed": failed,
            "charts": [c.model_dump(mode="json") for c in state.charts.values()], "words": words,
            "target_words": list(rule.words), "spent_usd": spent_usd(ctx)}


async def rewrite_section(ctx: Ctx, section_id: str, notes: str) -> dict[str, Any]:
    """Have one section written again by its writer, with its brief, its previous text and your notes
    (usually the editor's problems for it). Returns the new text."""
    state = ctx.deps
    brief = next((b for b in state.outline if b.id == section_id), None)
    if brief is None:
        return failure("rewrite_section", f"There is no section {section_id!r} in the outline.")
    if (blocked := over_budget(ctx)) is not None:
        return blocked
    result = await write_section(state, state.thesis or "", state.outline, brief, previous=state.sections.get(section_id),
                                 notes=notes)
    if not isinstance(result, Section):
        return result
    state.sections[section_id] = result
    return {"ok": True, "section": result.model_dump(mode="json")}


async def edit(ctx: Ctx, title: str, dek: str) -> dict[str, Any]:
    """The editor and checker reads the whole draft against the fact pool: repetition between sections,
    contradictions, numbers missing from the findings or different from them, missing citations, sections
    off their brief, advice-like tone, length. Give it your working title and dek. Returns a verdict (ready
    or fix) and problems with fixes; it changes nothing itself. At most two rounds."""
    state = ctx.deps
    if not state.sections:
        return failure("edit", "There is no written section to edit yet.")
    if state.edit_rounds >= 2:
        return failure("edit", "Two editing rounds are done. Fix what is left yourself in your final answer or leave it.")
    if (blocked := over_budget(ctx)) is not None:
        return blocked
    state.edit_rounds += 1
    sections = [state.sections[b.id] for b in state.outline if b.id in state.sections]
    rule = TIER_RULES[state.tier or "medium_report"]
    notes = await review(state, tier=state.tier or "", title=title, dek=dek, sections=sections, outline=state.outline,
                         length=rule.words)
    return notes.model_dump(mode="json") if not isinstance(notes, dict) else notes


async def prepare_mail(ctx: Ctx, subject: str, note: str | None = None) -> dict[str, Any]:
    """Set the subject of the mail to the person who asked, and an optional one-line personal note above the
    answer. Nothing is sent: the owner reads the draft first and sends it with a command."""
    if len(subject) > 90:
        return failure("prepare_mail", "Keep the subject to 90 characters.")
    ctx.deps.mail = {"subject": subject.strip(), "note": (note or "").strip() or None}
    return {"ok": True, "prepared": ctx.deps.mail, "sent": False}
