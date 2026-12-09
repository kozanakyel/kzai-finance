"""The main agent's plumbing without a paid model: a scripted model plays the lead.

It checks what the paid runs rely on: assess loads the size's skills from code (and with them the
chart tool), ask_desks fills the fact pool from desks working in parallel, draw_chart writes to the
store and files its rows, the output check sends back a piece that cites what the run never filed,
and the final Publication is assembled from the lead's own sections.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.charts.spec import ChartSpec
from app.charts.theme import finish, new_figure
from app.agents.desks.types import DeskReport, Finding
from app.evidence.log import Datum
from app.agents import registry
from app.agents.guards import lead as lead_guards
from app.agents.lead import run as lead
from app.agents.lead import tools as lead_tools
from app.agents.lead.types import TIER_RULES, LeadOutput, assemble
from app.workflows.agentic.weekly.flow import last_full_week
from app.agents import skills as loader
from app.tools import charts as chart_tool


def _fake_chart() -> ChartSpec:
    async def load(state, start, end, variant):
        return Datum("Test series", "https://example.test", {"summary": {"latest": 1}, "series": [{"date": str(start), "value": 1}]},
                     kind="test.series")

    def draw(data, start, end, variant):
        figure, axes = new_figure(1.6)
        axes.plot([0, 1], [0, 1])
        return finish(figure, "etf_flows")

    return ChartSpec(kind="etf_flows", load=load, draw=draw)


@pytest.fixture
def scripted(monkeypatch, run_state):
    """The lead with stand-in prompts and skills, desks that file one row each, and a fake chart."""
    monkeypatch.setattr(loader, "skill_meta", lambda name: {"name": name, "description": f"the {name} skill"})
    monkeypatch.setattr(loader, "skill_text", lambda name: f"Instructions of the {name} skill.")
    monkeypatch.setattr(registry, "instructions", lambda agent: "You are the lead in a test.")
    monkeypatch.setattr(chart_tool, "spec_of", lambda kind: _fake_chart() if kind == "etf_flows" else None)
    asked: list[str] = []

    async def fake_desk(state, brief):
        asked.append(brief.desk)
        row = await state.log.add(Datum(f"{brief.desk} source", None, {"value": 1}, kind=f"{brief.desk}.test"))
        return DeskReport(desk=brief.desk, reading=f"{brief.desk} reading",
                          findings=[Finding(statement=f"{brief.desk} fact", figure="1", as_of=str(state.window_end),
                                            evidence=[row.key])])

    monkeypatch.setattr(lead_tools, "run_desk", fake_desk)
    registry.build_agent.cache_clear()
    yield asked
    registry.build_agent.cache_clear()


def _calls(messages) -> list[str]:
    return [p.tool_name for m in messages if isinstance(m, ModelResponse) for p in m.parts if isinstance(p, ToolCallPart)]


async def test_a_short_analysis_end_to_end_without_a_paid_model(scripted, run_state):
    end = run_state.window_end
    start = end - timedelta(days=6)
    state = run_state

    def script(messages, info: AgentInfo) -> ModelResponse:
        done = _calls(messages)
        if "assess" not in done:
            return ModelResponse(parts=[ToolCallPart("assess", {"tier": "short_analysis", "reasons": "Two angles.",
                                                                "window_start": str(start), "window_end": str(end),
                                                                "desks": ["flows", "crowd"]})])
        if "ask_desks" not in done:
            brief = {"objective": "o", "questions": ["q"], "window_start": str(start), "window_end": str(end)}
            return ModelResponse(parts=[ToolCallPart("ask_desks", {"briefs": [{"desk": "flows", **brief}, {"desk": "crowd", **brief}]})])
        if "draw_chart" not in done:
            assert "draw_chart" in [t.name for t in info.function_tools], "assess opened the charts skill"
            return ModelResponse(parts=[ToolCallPart("draw_chart", {"kind": "etf_flows", "title": "Money left the ETFs",
                                                                    "reading": "Bars: daily net flow"})])
        flows_e = state.fact_pool["flows"].findings[0].evidence[0]
        output = {"tier": "short_analysis", "title": "The ETFs and the crowd sold together", "dek": "A test dek.",
                  "answer": f"Both sold [{flows_e}].",
                  "own_sections": [{"id": "o1", "title": "Both sold", "paragraphs": [f"The flows desk saw it [{flows_e}]."],
                                    "charts": ["c1"], "side": "market"}],
                  "section_order": ["o1"]}
        if done.count("final_result") == 0:
            output = {**output, "answer": "Both sold [E999999]."}       # first try cites a row the run never filed
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, output)])

    with lead.lead_agent().override(model=FunctionModel(script)):
        output, publication = await lead.run_lead(state, "A question for the test.")
    assert state.tier == "short_analysis" and state.assessment["desks"] == ["flows", "crowd"]
    assert sorted(scripted) == ["crowd", "flows"] and set(state.fact_pool) == {"crowd", "flows"}
    assert "c1" in state.charts and await state.store.exists(f"{state.prefix}/charts/c1.svg")
    assert state.charts["c1"].evidence.startswith("E") and state.log.get(state.charts["c1"].evidence).kind == "chart.etf_flows"
    assert publication.sections[0].charts == ["c1"] and "E999999" not in publication.answer
    assert any(r["agent"] == "lead" for r in state.cost.runs)


async def test_ask_desks_needs_assess_and_respects_the_size(scripted, ctx):
    answer = await lead_tools.ask_desks(ctx, [])
    assert answer["ok"] is False and "assess" in answer["error"]


def test_assembly_and_the_size_rules():
    from app.documents.types import Section

    written = {"s1": Section(id="s1", title="A", paragraphs=["x [E1]"]), "s2": Section(id="s2", title="B", paragraphs=["y [E2]"])}
    out = LeadOutput(tier="medium_report", title="T", dek="D", section_order=["o1", "s2", "s1", "s9"],
                     own_sections=[Section(id="o1", title="Open", paragraphs=["z [E1]"])])
    publication, missing = assemble(out, written)
    assert [s.id for s in publication.sections] == ["o1", "s2", "s1"] and missing == ["s9"]
    assert TIER_RULES["short_answer"].words[1] == 150 and TIER_RULES["weekly_issue"].charts == (10, 14)


def test_how_a_piece_was_made_stays_out_of_it():
    from app.documents.types import Publication, Section

    leaked = Publication(tier="weekly_issue", title="T", dek="D", answer="The editor round could not run: the editor tool "
                         "failed twice with a token-limit error. The owner should read the draft with that in mind.",
                         sections=[Section(id="s1", title="A", paragraphs=["The US budget deficit widened [E1]."])])
    problems = lead_guards.backstage_problems(leaked)
    assert len(problems) == 1 and problems[0].startswith("answer"), "the budget deficit is fine; the editor note is not"


def test_the_weekly_window_is_the_last_full_sunday_to_saturday_week():
    assert last_full_week(date(2026, 11, 15)) == (date(2026, 11, 8), date(2026, 11, 14))     # a Sunday
    assert last_full_week(date(2026, 11, 16)) == (date(2026, 11, 8), date(2026, 11, 14))     # the Monday after
    assert last_full_week(date(2026, 11, 21)) == (date(2026, 11, 8), date(2026, 11, 14))     # Saturday: the week is not over
    assert last_full_week(date(2026, 11, 22)) == (date(2026, 11, 15), date(2026, 11, 21))
