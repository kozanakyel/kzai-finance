# ai/services/simulation — Simulation LLM Services

## Purpose
Thin LLM service wrappers for the simulation pipeline (personality decision, scenario generator, game theory, market maker) plus the plan 007 engine mapper (`EngineParameterMapperService` → `EngineParameterSignals`). Each follows the project-wide interface: a single `execute(prompt: str) -> <schema>` that parses the raw LLM response into a validated Pydantic model.

## Rules
1. **`execute(prompt: str)` is the only public method** — no extra parameters. Agents build the prompt via `ai/prompts/` before calling.
2. **Services parse; agents handle errors.** If `json.loads()` or Pydantic validation fails, the service raises — the calling agent catches and returns its fallback. Services never fall back themselves.
   **An agent fallback must be flagged, not swallowed:** `FinancialPersonalityAgent` sets `PersonalityDecision.is_fallback=True`, and `SimulationReportAgent` turns that into a "Degraded population" entry in `SimulationResult.warnings`. A fallback carries `market_impact=0.0`, so the cohort's capital silently drops out of the pressure aggregate and it still dilutes the headcount herding measures — neither effect is visible in the numbers, so the run has to disclose it. A stored run that cannot distinguish "this cohort chose HOLD" from "this cohort never answered" misrepresents its own inputs.
6. **Do not add fence-stripping or "safe JSON" preprocessing.** Every simulation config sets `response_format={"type": "json_object"}`, so a markdown-fenced reply is not a reachable failure mode. Empty or truncated content is — and a lenient parser would convert that loud failure into a quiet one.
3. **Never hardcode model names** — read from the relevant `AI_SETTINGS.*_CONFIG`.
4. **`ensure_ascii=False` in every `json.dumps()`.**
5. **Services are stateless** — no caching, session state, or mutable class attributes.
