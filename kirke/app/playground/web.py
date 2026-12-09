"""Pydantic AI's chat UI (``Agent.to_web``) around one of Kirke's agents, bound to 127.0.0.1.

The agent gets a real RunState (kind chat, its own run row) so its tools file evidence and its
spend is counted; the page keeps the conversation in the browser. To keep a conversation in the
database, use ``main.py chat``. Never mount this on kirke-api: it holds model keys and no login.
"""
from __future__ import annotations

from typing import Any

from app.agents.registry import build_agent
from app.agents.spec import spec
from app.workflows.agentic.chat.flow import chat_state

LOCAL_HOSTS = ["127.0.0.1", "localhost"]


async def playground_app(name: str) -> Any:
    agent_spec = spec(name)
    deps = None
    if agent_spec.deps == "run":
        deps = await chat_state(None, agent=name)
    return build_agent(name).to_web(deps=deps, allowed_hosts=LOCAL_HOSTS)
