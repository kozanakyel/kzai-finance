# Plan 007 — LLM Parameter Mapper (M2)

> **Status:** ✅ Complete (2026-07-24) — shipped with 46 tests, live-verified both paths (§6) · **Cost:** one LLM call per `engine-map` run (~$0.005, gpt-5-mini class); $0 with `--signals`
> **Type:** Roadmap slice — Month 2 ([ROADMAP §5](../ROADMAP.md#5-roadmap--6-months): "LLM's role: map today's
> news/sentiment into engine parameters (one cheap call) — never per-step decisions")
> **Depends on:** [plan 006](006-population-engine.md) (engine shipped, exit criterion MET — θ defaults are the
> realism-tuned baseline this mapper perturbs)

---

## 1. Goal

The numeric engine (plan 006) is deliberately blind: it reproduces *unconditional* market statistics
(fat tails, volatility clustering) from behavioral feedback alone, with zero knowledge of what is
happening today. The daily pipeline, meanwhile, already distills today's news, sentiment and regime
into a typed `SimulationContext` (WS4). This plan wires the one connection the roadmap allows
between them: **one cheap LLM call per day** that reads the context and tilts the engine's tuned
default θ — so a fearful, high-uncertainty news day simulates differently from a euphoric one —
while every hard-won invariant stays intact: the engine remains pure numpy and zero-LLM, the tuned
defaults remain the neutral baseline, and the LLM can never emit an invalid or out-of-bounds θ.

```mermaid
flowchart LR
    CTX["SimulationContext<br/>(news, sentiment, RSI, market_stats)"] --> PROMPT["build_engine_mapper_prompt()"]
    PROMPT --> SVC["EngineParameterMapperService<br/>execute(prompt) — the one LLM call"]
    SVC --> SIG["EngineParameterSignals<br/>4 bounded floats + rationale"]
    SIG --> MAP["signals_to_params()<br/>pure python, deterministic, clipped"]
    DEF["EngineParams() defaults<br/>(plan 006 tuned θ)"] --> MAP
    MAP --> ENG["ai/engine run()/replicate()<br/>(unchanged, zero LLM)"]
    SVC -.->|"any failure"| FB["fallback: neutral signals<br/>→ exactly default θ"]
```

**Exit criterion:** `main.py engine-map --symbol BTCUSDT` prints today's signals, the resulting
gene deltas (only the genes that moved), and the realism report for the mapped θ next to the
default-θ reference — with the mapper's unit tests green and zero LLM calls anywhere in `ai/engine/`.

Out of scope, parked deliberately: the playground page (plan 008 renders what this plan computes),
the M3 GA (which calibrates the *baseline*, not the daily tilt), per-step LLM decisions (forbidden
by the roadmap), and persistence of mapped runs (plan 008 decides what the app stores).

---

## 2. The one decision that matters — signals, not genes

The tempting interface is "LLM emits an `EngineParams` delta" — 29 numbers. It is also the version
that cannot be trusted or tested: an LLM asked for raw gene values will anchor on whatever numbers
appear in the prompt, drift across model versions, and produce silent nonsense that only shows up
as a weird simulation. Instead the LLM's output is **four bounded, interpretable signals** — the
things a news/sentiment read can actually justify — and a **pure-python deterministic mapping**
turns signals into gene deltas:

| Signal | Range | Meaning | Genes it moves (sketch — exact factors fixed at implementation) |
| :-- | :-- | :-- | :-- |
| `crowd_excitement` | [−1, 1] | fear ↔ euphoria | `imitation_strength` ×(1 + 0.3·s); `herding_threshold` ÷ same |
| `directional_bias` | [−1, 1] | bearish ↔ bullish | `eps_entry` += 0.2·s; `eps_exit` −= 0.2·s |
| `news_shock` | [0, 1] | calm ↔ major-event day | `noise_sigma` ×(1 + s); `base_active_fraction` ×(1 + 0.5·s) |
| `uncertainty` | [0, 1] | consensus ↔ disagreement | `pareto_alpha` ×(1 + 0.2·s) (dispersed conviction → thinner whale dominance); `trend_beta` ×(1 − 0.3·s) |

Plus a `rationale: str` (surfaced in the app, never parsed). Three properties fall out:

1. **Identity at neutral** — all-zero signals map to *exactly* `EngineParams()`; pinned by test.
   A refused/failed/garbled LLM call degrades to the plan 006 tuned θ, never to something new.
2. **Bounded by construction** — the mapping clips every result to the gene bounds imported from
   `ai/engine/parameters.py` (the same constants `GENE_SPECS` uses; no second source of truth).
   `population_shares`, `capital_shares` and `memory_windows` are structurally untouchable: the
   mapping has no code path that writes them.
3. **Deterministic and unit-testable without an LLM** — `signals_to_params()` is a pure function;
   the LLM part is a thin, mockable service like every other simulation service.

---

## 3. Other design decisions

| # | Decision | Rationale |
| :-- | :-- | :-- |
| D1 | **The engine is never imported by the service/prompt layer, and `ai/engine/` imports nothing new.** The mapper lives in the existing simulation stack (`ai/agents/simulation/` etc.) and *emits* an `EngineParams`; only the agent's caller hands it to `ai/engine.run()`. | Preserves plan 006's invariant #1 (engine: zero LLM, zero network) with no exceptions to explain. |
| D2 | **Neutral fallback on every failure.** The agent catches all exceptions and returns `MappedEngineParams(params=EngineParams(), signals=NEUTRAL, fallback=True, rationale="mapper failed: …")`. | House rule (agents never raise) + property 1 above: a bad day for the LLM is just a default-θ day. |
| D3 | **Prompt names its numbers.** `build_engine_mapper_prompt()` serializes the context with `ensure_ascii=False` and explicitly distinguishes `volatility` (latest bar intraday range) from `market_stats.realized_vol_pct` (window σ), per the house volatility rule; it states each signal's range and that the reply is JSON. | The two-volatilities confusion is the project's canonical prompt bug; every prompt spells it out. |
| D4 | **Config via `AI_SETTINGS.ENGINE_MAPPER_CONFIG`** — gpt-5-mini class, `response_format={"type": "json_object"}`, `max_tokens=MIN_COMPLETION_TOKENS` (the 10k floor; reasoning models starve below it). | No hardcoded model names; the silent-starvation bug is already documented in `ai_settings.py`. |
| D5 | **CLI surface is a new `engine-map` subcommand**, not a flag on `engine-realism`. It builds today's `SimulationContext` via the existing `build_simulation_context` path, runs the mapper (the one paid call), then `replicate()` + `realism()` with the mapped θ and prints mapped-vs-default side by side. `--signals '{"crowd_excitement":0.5,…}'` bypasses the LLM entirely ($0 path for testing/demos). | `engine-realism` stays the plan 006 exit-criterion report on frozen defaults — mixing a paid call into it would break its "zero cost, always comparable" contract. |
| D6 | **The daily runner does *not* call the mapper yet.** Wiring it into `scripts/daily_run.py` (and persisting mapped runs) is a plan 008 decision, taken together with what the playground stores. | One slice at a time; the cost policy review happens where the recurring cost would be added. |

---

## 4. Files

**Schemas — `ai/schemas/simulation/engine_mapping.py` (new)**
- `EngineParameterSignals` — the four bounded signal fields (+ `rationale: str`), all defaulting
  to neutral; `NEUTRAL_SIGNALS` constant
- `MappedEngineParams` — `params: EngineParams`, `signals: EngineParameterSignals`,
  `fallback: bool`, JSON-safe for plan 008

**Mapping — `ai/engine/parameter_mapping.py` (new, pure python + pydantic, no LLM import)**
- `signals_to_params(signals, base: EngineParams | None = None) -> EngineParams` — the
  deterministic table from §2, clipping against the bounds constants already in `parameters.py`

**Prompt — `ai/prompts/simulation/engine_mapper_prompt.py` (new)**
- `ENGINE_MAPPER_SYSTEM_PROMPT` + `build_engine_mapper_prompt(context_json: str)`

**Service — `ai/services/simulation/engine_mapper_service.py` (new)**
- `EngineParameterMapperService.execute(prompt: str) -> EngineParameterSignals` (only public
  method besides `__init__`, mirrors `ScenarioGeneratorService`)

**Agent — `ai/agents/simulation/engine_mapper_agent.py` (new)**
- `EngineParameterMapperAgent.run(context: SimulationContext) -> MappedEngineParams`
  (async, catches everything, D2 fallback)

**Config** — `ai/config/ai_settings.py`: `ENGINE_MAPPER_CONFIG` (D4)

**CLI** — `main.py`: `engine-map` subcommand (D5) + whitelist/dispatch entries

**Docs** — `ai/agents/simulation/AGENTS.md` (new agent row), `ai/services/simulation/AGENTS.md`,
`ai/schemas/simulation/AGENTS.md`, `ai/prompts/AGENTS.md`, `ai/engine/AGENTS.md` (invariant #1
gains the pointer "the mapper feeds θ in from outside — see plan 007"), root `AGENTS.md`,
`README.md`, `docs/README.md`, `ROADMAP.md` §5/§6

No migration, no schema change, no new dependency.

---

## 5. Implementation order

Each step lands with its tests green before the next starts.

1. `EngineParameterSignals` / `MappedEngineParams` schemas → `test_engine_mapping_schemas.py`
2. `signals_to_params()` pure mapping → `test_parameter_mapping.py` (the load-bearing tests:
   identity at neutral; every output within gene bounds under extreme signals; shares/memory
   windows untouched; determinism)
3. Prompt builder → assertions it names both volatilities and every signal bound
4. Service (mirrors `ScenarioGeneratorService`) → unit test with `AsyncMock` at the LLM-client level
5. Agent with D2 fallback → unit test mocking `EngineParameterMapperService.execute` (service-level
   mock, per house testing rule): happy path, malformed JSON → fallback, exception → fallback
6. `AI_SETTINGS.ENGINE_MAPPER_CONFIG` + `main.py engine-map` → `test_engine_map_command.py` with
   stubbed price source + mocked agent, mirroring `test_engine_realism_command.py`
7. Docs sweep (§4 list) + flip this plan's status with live verification output

---

## 6. Verification

```bash
venv/Scripts/python.exe -m pytest tests/unit_tests/engine tests/unit_tests/simulation -q
venv/Scripts/python.exe -m pytest tests/unit_tests -q
# $0 path — bypasses the LLM, proves the mapping + CLI wiring:
venv/Scripts/python.exe main.py engine-map --symbol BTCUSDT --signals "{\"crowd_excitement\": 0.8, \"news_shock\": 0.6}"
# the one paid call (~$0.005) — run once, paste output here when flipping status:
venv/Scripts/python.exe main.py engine-map --symbol BTCUSDT
```

Acceptance: tests green; the `--signals` run shows only the §2 genes moving and the realism report
for mapped θ printed next to the default-θ reference; `main.py engine-realism` output is byte-for-byte
unaffected by this plan.

**Live result (2026-07-24, 465 Binance closes, 10 replications, seeds 42–51):**

```
Tests: full suite 378 passed, 78 skipped (332 → 378: +46 mapper tests)

$0 path — --signals {"crowd_excitement": 0.8, "news_shock": 0.6}:
  Gene deltas: noise_sigma 0.0120→0.0192 · imitation_strength 0.90→1.00 ·
               base_active_fraction 0.45→0.585   (3 genes; threshold tilt clipped at its bound)
  Realism distance: mapped 0.7442 vs default 1.0082

Paid path — 1 LLM call (gpt-5-mini):
  Signals: excitement +0.15 · bias −0.15 · shock 0.00 · uncertainty 0.35
  Rationale cited the actual payload numbers (sentiment 0.2, RSI 53.97, −1.4% momentum,
  "no material catalysts" headlines → shock 0.0) — no invented evidence.
  Gene deltas: imitation_strength 0.90→0.9405 · trend_beta 30→26.85 ·
               pareto_alpha 1.2→1.284 · eps_exit −0.30→−0.27
  Realism distance: mapped 1.1506 vs default 1.0077
```

Note the honest asymmetry: a hand-set "hype day" override *improved* the distance (σ moved toward
real), while the LLM's mild real-day tilt slightly worsened it — the mapper conditions the engine
on today's read; it does not claim to beat the calibrated baseline on unconditional statistics.

**Risks.** (1) *LLM emits out-of-range signals* → pydantic bounds reject → agent fallback (D2);
nothing invalid ever reaches the engine. (2) *Signal→gene factors are wrong* — they are a first
guess, like the original hand-set θ was; the factors live in one pure function, and plan 008's
playground makes their effect visible and cheap to revise. (3) *Scope creep toward per-step calls*
— the interface physically prevents it: one `SimulationContext` in, one θ out per day.

---

## 7. What this unblocks

- **Plan 008 (playground page)** — renders `MappedEngineParams` (signals + rationale + moved genes)
  above the engine's price paths; the `--signals` bypass gives the page a $0 interactive mode.
- **M4 report integration** — the daily report can quote "today's crowd state" from the signals
  with the rationale as prose, without new LLM calls.
- **M3 GA** — unchanged contract: the GA calibrates the baseline θ; the mapper's tilt composes on
  top of whatever baseline wins.

---

*For informational purposes only. Not financial advice.*
