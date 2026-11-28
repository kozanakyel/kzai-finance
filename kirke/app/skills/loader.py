"""The nine skills as capabilities the main agent loads on demand.

Each ``skills/<name>/SKILL.md`` becomes a PydanticAI deferred capability: the main agent sees
only the names and one-line descriptions until it loads one with ``load_capability`` (or ``assess``
loads it from code); then the body arrives as instructions and the skill's tools become callable.
``writing`` is not a skill file: it is the bundle of writer and editor tools that ``assess`` opens
for reports and the weekly issue.
"""
from __future__ import annotations

from typing import Any, Sequence

from pydantic_ai.capabilities import Capability

from app.prompts import skill_meta, skill_text

SKILLS: tuple[str, ...] = ("short-answer", "short-analysis", "report", "weekly-issue", "kzai-crowd", "research-craft",
                           "charts", "documents", "mail")
TIER_SKILL = {"short_answer": "short-answer", "short_analysis": "short-analysis", "medium_report": "report",
              "long_report": "report", "weekly_issue": "weekly-issue"}
WRITING = "writing"


def skill_capability(name: str, tools: Sequence[Any] = ()) -> Capability:
    meta = skill_meta(name)
    return Capability(id=name, description=meta.get("description") or name, instructions=skill_text(name),
                      tools=list(tools), defer_loading=True)


def capabilities(tools_by_skill: dict[str, Sequence[Any]], writing_tools: Sequence[Any] = ()) -> list[Capability]:
    """Every skill as a deferred capability with the tools it opens, plus the writing bundle."""
    caps = [skill_capability(name, tools_by_skill.get(name, ())) for name in SKILLS]
    if writing_tools:
        caps.append(Capability(id=WRITING, description="The section writers and the editor: write_sections, "
                                                       "rewrite_section and edit. Opened by assess for reports and the weekly issue.",
                               instructions="The writing tools are open: brief the writers with write_sections, check the draft "
                                            "with edit, and fix what it finds with rewrite_section.",
                               tools=list(writing_tools), defer_loading=True))
    return caps
