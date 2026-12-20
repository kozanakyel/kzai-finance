# Kirke's agents

Every agent is a folder here. The folder holds what the agent **is**; the code under `app/` holds
what it **does** at run time.

```
agents/
  lead/          agent.yaml  instructions.md     the main agent (Sonnet): sizes, briefs, writes, returns the piece
  chat/          agent.yaml  instructions.md     the owner's chat on the command line (main.py chat, main.py playground)
  kirke/         agent.yaml  instructions.md     Kirke in Studio, the owner's web chat (main.py studio)
  kzai/          agent.yaml  instructions.md     Studio's sub-agent for KZAI's crowd and market data (Haiku)
  research/      agent.yaml  instructions.md     Studio's web research sub-agent: Treg search, page reading, Treg MCP
  writer/        agent.yaml  instructions.md     one report section (Haiku)
  editor/        agent.yaml  instructions.md     checks a draft against the fact pool (Haiku)
  guard/         agent.yaml  instructions.md     Jev at the door: reads a question from the site
  scope/         agent.yaml  instructions.md     Jev at Studio's door: in Kirke's scope or not, and the language
  desks/<desk>/  agent.yaml  instructions.md     one research desk each (Haiku): crowd, bitcoin_chain, ...
config/models.yaml                               the roles: which model, max tokens, effort, caching; the fallback
skills/<name>/SKILL.md                           the skills an agent loads whole or on demand
```

`app.agents.registry.build_agent("desk_crowd")` reads the spec, the role and the instructions and
returns a ready Pydantic AI `Agent`. Nothing else builds agents.

## agent.yaml, field by field

| Field | Meaning | Example |
|---|---|---|
| `name` | unique; desks are `desk_<folder>` | `desk_flows` |
| `role` | a role of `config/models.yaml` | `desk` |
| `description` | one line: what it is for (quoted) | `"spot ETFs, IBIT, ..."` |
| `instructions` | the text file in this folder | `instructions.md` |
| `inline_skills` | skills appended whole to the instructions | `[kzai-crowd]` |
| `skills` | skills loaded on demand (deferred); a skill can open tools: `{charts: app.tools.charts:draw_chart}` | `[report, charts]` |
| `bundles` | a named group of tools opened together, with its own description and instructions | the lead's `writing` |
| `output` | `module:Type` of what it returns | `app.agents.desks.types:DeskReport` |
| `deps` | `run`: gets the run's `RunState` (evidence, bill, fact pool); `none`: no state | `run` |
| `tools` | single tools, `module:function` | `app.agents.lead.tools:assess` |
| `toolsets` | short names of `app/tools/<name>.py`'s `toolset` | `[market, flows]` |
| `guards` | output checks, `module:function(agent, ctx, output)`; raise `ModelRetry` to send the model back | `app.agents.guards.desk:cites_its_own_rows` |
| `retries` | how many times a guard may send it back | `2` |
| `limits` | `requests`, `tool_calls` per run | `{requests: 14}` |
| `dynamic_instructions` | `module:function(ctx) -> str`, added each run (the chat's memory) | `app.agents.chat.tools:kept_in_memory` |
| `history` | history processors `module:function(messages) -> messages` (the chat's trimming) | `app.agents.chat.tools:recent_turns` |

## Recipe 1: a new desk (a research sub-agent the lead can brief)

A desk is the usual way to add a new kind of research: the lead briefs it with `ask_desks`, it
reads its own data and returns a `DeskReport` whose every finding cites evidence its tools filed.

1. **Its tools.** `app/tools/<desk>.py` with `toolset = FunctionToolset([...])`. Each tool calls a
   source in `app/sources/` and files the result with `filed(ctx, ...)` so it gets an evidence id.
   Numbers are computed in code, never by the model.
2. **Its folder.** `agents/desks/<desk>/agent.yaml`, copied from a neighbour:

   ```yaml
   name: desk_<desk>
   role: desk
   description: "<one line: what this desk knows>"
   instructions: instructions.md
   output: app.agents.desks.types:DeskReport
   retries: 2
   limits: {requests: 14}
   toolsets: [market, <desk>]
   guards: [app.agents.guards.desk:cites_its_own_rows]
   ```

   and `agents/desks/<desk>/instructions.md`: who it is, what it covers and does not, its tools,
   how it reports. Copy the shape of `agents/desks/flows/instructions.md`.
3. **Tell the lead and the chat it exists.** Add a row to the desk table in section 7 of
   `agents/lead/instructions.md` (what it knows, what it does not know) and to the table in
   `agents/chat/instructions.md`. If the lead's sizes should use it, say so in section 4.
   The desk name becomes a valid `DeskName` by itself (`app/agents/desks/types.py` reads the folders).
4. **Test it.** `pytest tests/test_registry.py` (it builds, its role and skills exist, both
   tables name it). Then try it by hand:

   ```bash
   python main.py playground --agent desk_<desk>
   ```

   and once with a real model: `pytest --paid tests/test_paid_agents.py -k <desk>` (it runs
   every desk folder; add the new desk's test question to `QUESTIONS` there).

## Recipe 2: another kind of sub-agent (not a desk)

For an agent with its own output (a scorer, a reviewer, a planner) that the lead or a workflow calls:

1. `agents/<name>/agent.yaml` and `instructions.md`; pick or add a role in `config/models.yaml`.
2. Its output type in `app/agents/<name>/types.py`; its tools in `app/agents/<name>/tools.py`;
   its output check, if any, in `app/agents/guards/<name>.py`.
3. The code that runs it in `app/agents/<name>/run.py`, following `app/agents/desks/run.py`:
   `build_agent(name).run(text, deps=state, usage_limits=usage_limits(name))`, then
   `state.cost.add_run(name, model_key(name), result.usage)` so the run's bill includes it.
4. Give the caller a tool that calls `run.py` (for the lead: in `app/agents/lead/tools.py`,
   listed under `tools:` or a skill in `agents/lead/agent.yaml`), and tell the caller in its
   instructions when to use it.
5. `tests/test_registry.py` covers the build; add a scripted-model test of the tool (see
   `tests/test_orchestration.py`), and try it in `main.py playground --agent <name>`.

## Recipe 3: a new workflow

- **A model decides** (a run of agents): `app/workflows/agentic/<flow>/flow.py`. Open the run
  with `open_run` and run the lead with `execute` from `app/workflows/agentic/common.py`, as
  `answer/flow.py` does.
- **Plain code, no model** (a mail, a sync, a publish step): `app/workflows/deterministic/<flow>/flow.py`.
- If the worker should do it by itself, give it `async def run_if_due() -> dict | None` and add a
  `Scheduled(...)` line to `SCHEDULE` in `app/workflows/__init__.py`. Each step runs in its own
  try, so a failing step never stops the others. Add a `main.py` command to run it by hand.

## Models

`config/models.yaml` holds the roles. To move every desk to another model, change one line:

```yaml
roles:
  desk: {model: "anthropic:claude-haiku-5-5", max_tokens: 16000, cache_instructions: 5m, cache_messages: true}
```

`provider:model` takes `anthropic`, `openai`, `deepseek` and `openrouter`. Every Claude role falls
back to `fallback`. A change here or in any `agents/**` file changes the runs' `prompt_version`.
