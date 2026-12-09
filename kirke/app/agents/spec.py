"""What an agent is made of: ``agents/<name>/agent.yaml`` read into an ``AgentSpec``.

    agents/lead/agent.yaml               the main agent
    agents/desks/<desk>/agent.yaml       a research desk (the folder name is the desk's name)
    agents/<name>/instructions.md        the agent's own instructions, next to its yaml

An agent's *what* lives in these files: its role (model, in config/models.yaml), its instructions,
the skills it reads whole (``inline_skills``) or loads on demand (``skills``), its tools and
toolsets, its output type, its limits and the checks its output must pass (``guards``). Its *how*
stays in Python: the tools, the checks and the arithmetic. ``app/agents/registry.py`` builds the
PydanticAI agent from a spec.

Code is named as ``module.path:attribute`` (``app.agents.lead.tools:assess``); a toolset by its
short name (``crowd`` is ``app/tools/crowd.py``'s ``toolset``).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from app.config.settings import REPO_ROOT

AGENTS_DIR = REPO_ROOT / "agents"
DESKS_DIR = AGENTS_DIR / "desks"


class SkillRef(BaseModel):
    """A skill the agent loads on demand, and the tools that open with it."""

    name: str
    tools: list[str] = Field(default_factory=list)


class Bundle(BaseModel):
    """A deferred capability with no SKILL.md: a set of tools and a line of instructions."""

    name: str
    description: str
    instructions: str
    tools: list[str] = Field(default_factory=list)


class Limits(BaseModel):
    requests: int | None = None      # model requests per run of this agent
    tool_calls: int | None = None    # tool calls per run (a desk's comes from its brief)


class AgentSpec(BaseModel):
    name: str
    role: str                                        # a role of config/models.yaml
    description: str
    instructions: str = "instructions.md"
    inline_skills: list[str] = Field(default_factory=list)
    output: str                                      # module:Type
    deps: Literal["run", "none"] = "run"             # run: the run's RunState (app/runtime/state.py)
    retries: int = 1
    limits: Limits = Field(default_factory=Limits)
    tools: list[str] = Field(default_factory=list)
    toolsets: list[str] = Field(default_factory=list)
    skills: list[str | SkillRef] = Field(default_factory=list)
    bundles: list[Bundle] = Field(default_factory=list)
    guards: list[str] = Field(default_factory=list)
    dynamic_instructions: list[str] = Field(default_factory=list)   # module:function(ctx) -> str, per run
    history: list[str] = Field(default_factory=list)                # module:function(ctx, messages) -> messages
    folder: Path = Field(default=AGENTS_DIR, exclude=True)

    @property
    def skill_refs(self) -> list[SkillRef]:
        return [s if isinstance(s, SkillRef) else SkillRef(name=s) for s in self.skills]

    @property
    def instructions_path(self) -> Path:
        return self.folder / self.instructions


@lru_cache
def all_specs() -> dict[str, AgentSpec]:
    """Every agent under ``agents/``, by name."""
    specs: dict[str, AgentSpec] = {}
    for path in sorted(AGENTS_DIR.glob("**/agent.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        spec = AgentSpec(**raw, folder=path.parent)
        if spec.name in specs:
            raise ValueError(f"two agents are named {spec.name!r}: {specs[spec.name].folder} and {path.parent}")
        specs[spec.name] = spec
    return specs


def spec(name: str) -> AgentSpec:
    specs = all_specs()
    if name not in specs:
        raise KeyError(f"no agent {name!r} under agents/; agents: {', '.join(specs)}")
    return specs[name]


def desk_names() -> tuple[str, ...]:
    """The desks, by folder name, in the order the lead's instructions list them."""
    order = ("crowd", "bitcoin_chain", "ethereum", "flows", "derivatives", "macro", "news")
    found = sorted(p.parent.name for p in DESKS_DIR.glob("*/agent.yaml"))
    return tuple([d for d in order if d in found] + [d for d in found if d not in order])


def desk_agent_name(desk: str) -> str:
    return f"desk_{desk}"
