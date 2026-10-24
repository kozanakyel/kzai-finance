# Plan 020 — Society and arena: a person without a wallet

**Status:** stage A implemented 2026-10-24 (owner: stage A now, stage B only once a second
arena is named). Verified: free tier 478 passed; paid crowd tier green; the belief roll-up
recomputed from 13 stored days' `persona_days` rows equals every stored `payload.belief`;
a re-run of 2026-10-23 matched the stored run on all 38 `state_before`, deposit and
`order_source` rows (the 2 reflex and 1 asleep rows included) — only the model's own
reads and actions moved. `personas-sync` dry run: 38 unchanged. Stage B not started.

Trigger: an outside review (2026-10-24) of the plan 019 split. Its finding, checked against
the code: `core/society` and `ai/society` are already free of `core.btc` / `ai.btc`
imports, but a *person* is still a BTC thing — `Persona` (`core/btc/models.py`) carries
`symbol`, `initial_cash_usd`, `initial_btc_fraction`, `sees_whale_alert`; and the most
domain-neutral output of the whole run, `belief_balance`, lives in `core/btc/aggregate.py`
and reads `PersonaState.equity_usd` / `cash_usd` directly. A crowd that reads a newspaper
about a match, an election or a product launch has no wallet, so today it cannot be
built without copying `ai/btc`.

What the review got wrong, also checked: the tables need no `arena` column. Every crowd
table is keyed and indexed by `population_id` (`btc-v2`); a second arena is a second
population (`nba-v1`). No migration in this plan.

---

## 1. The test of the abstraction

Thirty-six people, no wallets, one newspaper, one question ("who wins / what happens"),
and the day's output is `belief_balance` + each person's `read` and evidence. If that day
can be described with `core/society` alone, the split is right. Today it cannot, for two
reasons that are fixable without touching the BTC chain:

1. `belief_balance` weights by equity and measures pent-up demand in cash. Without money
   there is no weight and no pent-up.
2. `Persona` cannot be constructed without `symbol` and `initial_cash_usd`.

Everything else that assumes a wallet — reflexes, the ledger, `core/btc/attention.py`,
`heads_asleep`/`can_buy`, the reflex→decide→ledger order in `ai/btc/chain.py` — is the
BTC arena and *should* assume one. Stage B, not A.

## 2. Stage A — additive, zero drift

### A1. `core/society/aggregate.py::belief_balance`

A generic head-count-and-weight roll-up over `(read, weight, can_act_for, can_act_against,
blocked_for_amount, blocked_against_amount)` rows, or over a small `BeliefRow` model —
whichever reads cleaner, but pydantic, never a bare tuple in the public signature.
`weight=None` on every row means head-count only: the weighted balance then *equals* the
head balance and the pent-up amounts are `None` (nothing to be pent up). When no row
carries a read, everything is `None` (rule 13: never 0).

`core/btc/aggregate.py::belief_balance(rows)` keeps its exact signature and output: it maps
`(read, state, can_buy, can_sell)` to the generic rows with `weight = state.equity_usd`,
`blocked_for_amount = state.equity_usd`, `blocked_against_amount = state.cash_usd`, and
returns the same eight keys with the same rounding. The existing tests in
`tests/unit_tests/crowd/test_decision_validator.py` and `test_aggregate.py` stay green
unchanged; a new free test asserts that the BTC wrapper and the generic function agree on
a hand-built crowd, and that a wallet-less crowd gives a head balance and `None` pent-up.

### A2. `Person` in `core/society/models.py`, `Persona(Person)` in `core/btc/models.py`

`Person` holds what every arena needs: `population_id`, `persona_code`, `model_provider`,
`model`, `reasoning_effort`, `traits`, `subtype`, `home_path`, `card_hash`, `created_at`.
`Persona` becomes a subclass adding the BTC stake: `symbol`, `archetype`, `reads`,
`sees_whale_alert`, `sees_retail_chatter`, `initial_cash_usd`, `initial_btc_fraction`.

Field names, defaults and validators do not change, so every importer
(`ai/btc/*`, `api/*`, `infra/db/*`, `scripts/*`, 30+ test files) keeps working without an
edit, the `personas` row mapper is untouched, and `btc-v1` still equals what
`build_population` mints (`tests/unit_tests/crowd/test_population.py`).

`PersonaSpec` (`core/btc/spec.py`) stays where it is for now: the yaml *schema* is the
arena's. The folder *contents* do not move — `card.md` and `voice.md` are already
money-free.

### A3. `persona.yaml` may nest the stake under `arena:`

The loader (`ai/btc/population.py::load_home` → `PersonaSpec`) accepts both shapes:

```yaml
# today (all 38 btc-v2 folders stay like this in stage A)
wallet: {initial_cash_usd: ..., initial_btc_fraction: ...}
reads: {...}
sees_whale_alert: true
sees_retail_chatter: false
reflexes: {...}
sizes: {...}

# also accepted from stage A on
arena:
  btc:
    wallet: {...}
    reads: {...}
    sees_whale_alert: true
    sees_retail_chatter: false
    reflexes: {...}
    sizes: {...}
```

Both parse to the same `PersonaSpec`; `spec_to_yaml` keeps writing the flat shape so a
`personas-sync --dry-run` on the current folders shows nothing. A free test loads one
spec from each shape and asserts equality. The 38 files are **not** rewritten in stage A —
that is a reviewed diff on its own, when stage B needs it.

### A4. Docs

`AGENTS.md` "Society and arena" block: `core/society` gains `aggregate.py` (belief) and
the `Person` model; the `Persona` sentence changes to "`Persona` extends `Person` with the
BTC stake". `docs/ARCHITECTURE.md` likewise, one paragraph.

### Acceptance for A

- `pytest` (free tier) green; `pytest --run-db --run-cost -k "crowd or society or aggregate"`
  green where it was green before.
- One stored day replayed (`main.py crowd --mode replay` or the equivalent current flag)
  after the change: `verdict`, `flow_ratio`, `belief_balance`, `pent_up_*`, head counts
  and every `persona_days` row equal the stored run. Replay re-reads the stored paper, so
  the only drift possible is the model's own non-determinism in `decide`; reflex,
  schedule and asleep rows must be identical, and the belief roll-up computed from the
  stored reads must be identical.
- `personas-sync --dry-run` on `btc-v2`: no changes.

## 3. Stage B — the stake becomes optional (not now)

Only after a second arena is named. Shape, so A does not paint B into a corner:

- `core/interfaces/society.py::Arena` protocol: `stake_model | None`, `attention(...)`,
  `decision_schema`, `aggregate(...) -> verdict | None`. Written against two concrete
  arenas, never one.
- `ai/btc/chain.py` splits into the society day (attention draw → read → judge → talk →
  belief roll-up) and the BTC day that wraps it (deposits → reflexes → ledger → book →
  payoff). The society day is what a wallet-less arena runs alone.
- `ai/btc/validator.py` "numbers in input" grounding without wallet numbers.
- The 38 yaml files move their stake under `arena: btc:`; `PersonaSpec` splits into the
  society part and the arena part.
- A second population folder, its own `attention.py`, its own newspaper sections.

The one risk the review named is real and is all in B: the chain's fixed
reflex→decide→ledger order. A does not touch it.

## 4. What is explicitly out

- No `arena` column, no migration (§ above).
- No change to any prompt text, `card.md` or `voice.md`.
- No change to the verdict math, the ledger, reflexes or the payoff matrix.
- No second arena code.
