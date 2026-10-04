# ai/services/simulation — Crowd LLM Services

## Purpose
Thin LLM service wrappers for the ledgered crowd: `persona_decision_service.py`
(checklist prompt, plans 015–018, returns a validated `PersonaDecision`),
`persona_decide_service.py` (the judgement `decide` task of plan 019 stage 3: parses,
maps conviction to the person's own size table from `me.sizes` inside the prompt, runs
the grounding validator and raises `UngroundedAnswer` so the agent can repair once),
`persona_onboard_service.py` (drafts a card and voice for a new home folder),
`persona_talk_service.py` (the evening `talk` task of plan 019 stage 5: one group message in
the person's voice, every number checked against the input — a message with an invented
number raises and nothing is stored for that person; words never move money),
`persona_reflect_service.py` (the Sunday `reflect` task of plan 019 stage 6: one to three
beliefs, each kept only when its `from_fact` is one of the person's `my_experience` facts and
its numbers are in the input — `core/crowd/experience.py::beliefs_grounded`; an empty reply
keeps last week's beliefs) and
`crowd_analyst_service.py` (one call per day, returns a `CrowdNarrative`). The
personality/scenario/game-theory/market-maker services of the six-archetype chain
were deleted on 2026-09-18 (plan 016 stage 2).

## Rules
1. **`execute(prompt: str)` is the only public method** — no extra parameters. Agents
   build the prompt via `ai/prompts/` before calling.
2. **Services parse; agents handle errors.** If `json.loads()` or Pydantic validation
   fails, the service raises — the calling agent catches and returns its flagged
   fallback. Services never fall back themselves.
3. **Do not add fence-stripping or "safe JSON" preprocessing** for the OpenAI configs:
   they set `response_format={"type": "json_object"}`, so a fenced reply is not a
   reachable failure mode. The one deliberate exception is gpt-oss-20b on Groq, which
   is parsed from text because Groq's validator rejected valid answers.
4. **Never hardcode model names** — persona models come from `AI_SETTINGS.persona_config(model_key)`,
   the analyst from `AI_SETTINGS.CROWD_ANALYST_CONFIG`.
5. **`ensure_ascii=False` in every `json.dumps()`.**
6. **Services are stateless** beyond their own client — no caching or shared mutable
   class attributes; token usage is read per instance.
