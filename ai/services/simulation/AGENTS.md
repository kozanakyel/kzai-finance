# ai/services/simulation — Simulation LLM Services

## Purpose
Thin LLM service wrappers for the simulation pipeline (personality decision, scenario generator, game theory, market maker). Each follows the project-wide interface: a single `execute(prompt: str) -> <schema>` that parses the raw LLM response into a validated Pydantic model.

## Rules
1. **`execute(prompt: str)` is the only public method** — no extra parameters. Agents build the prompt via `ai/prompts/` before calling.
2. **Services parse; agents handle errors.** If `json.loads()` or Pydantic validation fails, the service raises — the calling agent catches and returns its fallback. Services never fall back themselves.
3. **Never hardcode model names** — read from the relevant `AI_SETTINGS.*_CONFIG`.
4. **`ensure_ascii=False` in every `json.dumps()`.**
5. **Services are stateless** — no caching, session state, or mutable class attributes.
