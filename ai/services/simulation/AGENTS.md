# ai/services/simulation — Simulation LLM Services

## Purpose

Thin LLM service wrappers for the simulation pipeline. Each service follows the project-wide interface: a single `execute(prompt: str) -> <schema>` method. Services parse the raw LLM response and return a validated Pydantic model.

## Files

| File | Class | Returns |
| :--- | :--- | :--- |
| `personality_decision_service.py` | `PersonalityDecisionService` | `PersonalityDecision` |
| `scenario_generator_service.py` | `ScenarioGeneratorService` | `OracleScenarioSet` |
| `game_theory_service.py` | `GameTheoryService` | `GameTheoryEvaluation` |
| `market_maker_service.py` | `MarketMakerService` | `MarketMakerDecision` |

## Service Contract

```python
class PersonalityDecisionService:
    async def execute(self, prompt: str) -> PersonalityDecision:
        """
        Input (prompt): JSON string of SimulationContext + personality profile metadata.
        Output: PersonalityDecision parsed from LLM JSON response.
        """
```

## Rules

1. **`execute(prompt: str)` signature only.** No additional parameters. Agents build the prompt via `ai/prompts/simulation/` before calling the service.
2. **Services parse JSON, agents handle errors.** If `json.loads()` or Pydantic validation fails, the service raises. The calling agent catches and returns its fallback value.
3. **Never hardcode model names in services.** Use `AI_SETTINGS.PERSONALITY_AGENT_CONFIG` (etc.) — never `"gpt-5-mini"` inline.
4. **`ensure_ascii=False` in all `json.dumps()` calls.**
5. **Services are stateless.** No internal caching, session state, or mutable class attributes.
