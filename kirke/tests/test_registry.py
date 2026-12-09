"""Every agent under agents/ builds from its spec, and the pieces a new agent must touch agree:
its role is in config/models.yaml, its skills exist, every desk is in the lead's desk table, and
the worker's schedule names functions that exist. No model is called."""
from __future__ import annotations

import inspect

import pytest

from app.agents import registry
from app.agents.prompts import read_text
from app.agents.spec import AGENTS_DIR, all_specs, desk_agent_name, desk_names, spec
from app.config.settings import REPO_ROOT
from app.infra.llm.models import role_names
from app.workflows import SCHEDULE


@pytest.mark.parametrize("name", sorted(all_specs()))
def test_every_agent_builds_from_its_spec(name):
    agent_spec = spec(name)
    assert agent_spec.role in role_names(), f"{name}: role {agent_spec.role!r} is not in config/models.yaml"
    assert agent_spec.instructions_path.is_file()
    assert agent_spec.description.strip()
    for skill in [*agent_spec.inline_skills, *(s.name for s in agent_spec.skill_refs)]:
        assert (REPO_ROOT / "skills" / skill / "SKILL.md").is_file(), f"{name}: no skill {skill!r}"
    agent = registry.build_agent(name)
    assert agent.name == name
    assert registry.usage_limits(name).request_limit == agent_spec.limits.requests


def test_every_desk_is_an_agent_and_in_the_leads_desk_table():
    lead_text = (AGENTS_DIR / "lead" / "instructions.md").read_text(encoding="utf-8")
    chat_text = (AGENTS_DIR / "chat" / "instructions.md").read_text(encoding="utf-8")
    for desk in desk_names():
        assert desk_agent_name(desk) in all_specs()
        assert f"| {desk} |" in lead_text or f"`{desk}`" in lead_text, f"desk {desk} is not in agents/lead/instructions.md"
        assert f"| {desk} |" in chat_text, f"desk {desk} is not in agents/chat/instructions.md"
        assert (REPO_ROOT / "app" / "tools" / f"{desk}.py").is_file()


def test_instructions_are_the_file_then_the_inline_skills():
    writer = spec("writer")
    text = registry.instructions(writer)
    assert text.startswith(writer.instructions_path.read_text(encoding="utf-8").strip())
    for skill in writer.inline_skills:
        assert f"# The {skill} skill" in text
    assert read_text  # the prompt reader stays importable for the reprint check


def test_the_schedule_names_real_functions():
    for step in SCHEDULE:
        target = registry.load(step.target)
        assert inspect.iscoroutinefunction(target), step.target
