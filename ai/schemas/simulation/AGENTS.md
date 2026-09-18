# ai/schemas/simulation — Simulation Pydantic Schemas

## Purpose
Two contracts survive the six-archetype chain (deleted 2026-09-18, plan 016 stage 2):

- `personality.py` — `FinancialPersonalityType` (the archetype enum the crowd's cohorts
  are keyed by), `FinancialPersonalityProfile`, and the small enums around them.
- `crowd_narrative.py` — `CrowdNarrative`, the analyst note stored under
  `crowd_runs.payload["narrative"]`.

The crowd's own money models (`Persona`, `PersonaState`, `PersonaDecision`,
`PersonaOrder`, `PersonaDayRecord`, `CrowdRunRecord`) live in `core/domain/crowd.py`,
not here, because `core` may not import `ai`.

## Rules
1. **No logic in schemas** — validators only for normalization (strip, lower).
2. **No LLM imports** — schemas must not import from `ai/agents/` or `ai/services/`.
3. **Enums inherit `(str, Enum)`** so they serialize correctly to JSON.
4. **`CrowdNarrative.disclaimer` is always non-empty**, including on the fallback path
   (`is_fallback=True` plus `fallback_reason`).
5. **Statistics are nullable, never invented.** Zero is a measurement, null is the
   absence of one.
