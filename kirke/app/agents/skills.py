"""Skills as capabilities an agent loads on demand.

Each ``skills/<name>/SKILL.md`` becomes a PydanticAI deferred capability: the agent sees only the
name and the one-line description until it loads one with ``load_capability`` (or ``assess`` loads
it from code); then the body arrives as instructions and the skill's tools become callable. Which
agent has which skill, and which tools a skill opens, is written in the agent's ``agent.yaml``.

A bundle (the main agent's ``writing``) is a capability with no SKILL.md: tools and one line of
instructions. ``TIER_SKILL`` says which skill each answer size loads.
"""
from __future__ import annotations

from typing import Any, Sequence

from pydantic_ai.capabilities import Capability

from app.agents.prompts import skill_meta, skill_text

TIER_SKILL = {"short_answer": "short-answer", "short_analysis": "short-analysis", "medium_report": "report",
              "long_report": "report", "weekly_issue": "weekly-issue"}
WRITING = "writing"


def skill_capability(name: str, tools: Sequence[Any] = ()) -> Capability:
    meta = skill_meta(name)
    return Capability(id=name, description=meta.get("description") or name, instructions=skill_text(name),
                      tools=list(tools), defer_loading=True)


def bundle_capability(name: str, description: str, instructions: str, tools: Sequence[Any] = ()) -> Capability:
    return Capability(id=name, description=description, instructions=instructions, tools=list(tools), defer_loading=True)
