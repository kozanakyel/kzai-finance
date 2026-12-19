"""Build any of Kirke's agents from its spec: ``build_agent("lead")``, ``build_agent("desk_crowd")``.

    spec      agents/<name>/agent.yaml (app/agents/spec.py)
    model     config/models.yaml, by the spec's role (app/infra/llm/models.py)
    text      agents/<name>/instructions.md, followed by its inline skills
    tools     the spec's tools and toolsets, imported by name
    skills    deferred capabilities with the tools they open (app/agents/skills.py)
    guards    output validators: each may send the model back with ModelRetry
    dynamic   instructions written per run from the deps (the chat's memory), after the text
    history   history processors run before each model request (the chat's trimming)

One agent per name, built once. ``model_key`` and ``usage_limits`` give the run code the agent's model
(for the bill) and its limits.
"""
from __future__ import annotations

import importlib
from functools import lru_cache
from typing import Any, Callable

from pydantic_ai import Agent, RunContext
from pydantic_ai.capabilities import ProcessHistory
from pydantic_ai.usage import UsageLimits

from app.agents.prompts import with_skills
from app.agents.skills import bundle_capability, skill_capability
from app.agents.spec import AgentSpec, spec
from app.infra.llm.models import build_model, role


def load(ref: str) -> Any:
    """``module.path:attribute`` -> the attribute."""
    module, sep, attribute = ref.partition(":")
    if not sep:
        raise ValueError(f"{ref!r} must be module.path:attribute")
    return getattr(importlib.import_module(module), attribute)


def toolset(name: str) -> Any:
    """A toolset by its short name: ``crowd`` is ``app/tools/crowd.py``'s ``toolset``."""
    return load(f"app.tools.{name}:toolset")


def instructions(agent: AgentSpec) -> str:
    """The agent's instructions as the model sees them: its file, then each inline skill whole."""
    text = agent.instructions_path.read_text(encoding="utf-8")
    return with_skills(text, agent.inline_skills)


def model_key(name: str) -> str:
    """``provider:model`` of the agent's role, for the run's bill and the trace."""
    return role(spec(name).role).model


def usage_limits(name: str, **override: int | None) -> UsageLimits:
    """The agent's limits from its spec; a caller may set ``tool_calls`` per run (a desk's brief)."""
    limits = spec(name).limits
    tool_calls = override.get("tool_calls", limits.tool_calls)
    return UsageLimits(request_limit=override.get("requests", limits.requests) or None, tool_calls_limit=tool_calls)


def _guard(agent: AgentSpec, check: Callable[..., Any]) -> Callable[[RunContext[Any], Any], Any]:
    def validate(ctx: RunContext[Any], output: Any) -> Any:
        return check(agent, ctx, output)

    validate.__name__ = getattr(check, "__name__", "guard")
    return validate


@lru_cache
def build_agent(name: str) -> Agent[Any, Any]:
    agent = spec(name)
    row = role(agent.role)
    text: Any = instructions(agent)
    if agent.dynamic_instructions:
        text = [text, *(load(ref) for ref in agent.dynamic_instructions)]
    kwargs: dict[str, Any] = {"output_type": load(agent.output), "instructions": text,
                              "name": agent.name, "retries": agent.retries}
    if agent.deps == "run":
        from app.runtime.state import RunState

        kwargs["deps_type"] = RunState
    if agent.tools:
        kwargs["tools"] = [load(ref) for ref in agent.tools]
    if agent.toolsets:
        kwargs["toolsets"] = [toolset(n) for n in agent.toolsets]
    capabilities = [skill_capability(s.name, [load(ref) for ref in s.tools]) for s in agent.skill_refs]
    capabilities += [bundle_capability(b.name, b.description, b.instructions, [load(ref) for ref in b.tools])
                     for b in agent.bundles]
    capabilities += [ProcessHistory(load(ref)) for ref in agent.history]
    # Reports to Studio's live feed while a Studio turn runs; does nothing anywhere else.
    from app.studio.activity import Activity

    capabilities.append(Activity())
    kwargs["capabilities"] = capabilities
    settings = row.settings()
    if settings is not None:
        kwargs["model_settings"] = settings
    built: Agent[Any, Any] = Agent(build_model(row.model), **kwargs)
    for ref in agent.guards:
        built.output_validator(_guard(agent, load(ref)))
    return built
