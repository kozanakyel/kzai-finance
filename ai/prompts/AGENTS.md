# AI Prompts Guide

## Scope
All LLM prompt templates for the pipeline: the newspaper (query + digest), the
sentiment scorer, the crowd's persona prompts and the crowd analyst. Pure string
constants and builder functions — no I/O, no imports from `infra/`. This is the
*only* place prompt strings may live (see root rule 8). The six-archetype prompts
(personality, scenario, market maker, game theory, population summary, report
writer, customer narrative, weekly review, translation) were removed on 2026-09-18
(plan 016 stage 2).

## Cross-Prompt Rules
1. **System prompts are module-level constants; user prompts are builder functions.** Builders return `json.dumps({...}, ensure_ascii=False)`. Do not mix the two patterns or inline data into a system-prompt constant.
2. **System prompts must contain a `JSON INPUT SCHEMA` section** documenting the shape of the user-prompt JSON, so the paired service can rely on field names.
3. **Prompts that expect JSON output must instruct JSON-only output** matching the corresponding schema.
4. Update prompts here only; services pick them up via `AI_SETTINGS`. Never inline a prompt string in a service or agent.
5. **A prompt is never handed a value that was not measured.** Nullable inputs are emitted as `null` (or omitted) and the prompt states what null means — missing information, never "no news today" or "zero".

## Sentiment Prompt
- Scores five float fields (`politics_score`, `fed_score`, `trader_score`, `bitcoin_score`, `overall_score`) plus `explanation`, in range `-1.0..+1.0`. Adding few-shot examples here to recalibrate is safe and encouraged.

## Newspaper Prompts (plan 014)
- `newspaper_query_prompt.py` writes the per-theme search queries; `newspaper_digest_prompt.py` distils the raw sources into the per-theme digest. A theme with nothing usable is `null`, never a written-out "quiet day". The theme keys are pinned by `ai/schemas/crypto/newspaper_digest.py::NEWSPAPER_THEMES`.

## Persona Prompts (plan 015)
- `persona_prompts.py` holds one system prompt per archetype and `build_persona_user_prompt(payload)`, which serialises the seven fixed blocks in order (`me, market, sentiment, my_pages, social, wallet, my_journal`) and emits missing blocks as `null`. The person (code, backstory, traits, wallet, pages, journal) is always user-message data; the archetype constant never contains a person.
- **Triggers are listed in priority order with a stated PRIORITY rule, size ranges, and a CAPS line that mirrors `ai/config/crowd_config.py`.** The ledger enforces the caps regardless; keep the numbers in sync so the model sizes honestly.
- **At least three worked examples per archetype (BUY / SELL / HOLD) with wallet states**, at least one refusing the obvious call in character, and one showing a trigger conflict resolved by priority. `tests/unit_tests/crowd/test_persona_agent.py` pins the contract.
- **Per-person thresholds are `me.*` fields, never constants (plan 018).** An archetype with `trigger_traits` in `ai/config/crowd_config.py` names them in its triggers (`me.take_profit_pct`, …), states a default for when one is missing, and shows them in every example's `me` block. FOMO is the first; mood alone never fires its chase — a price move past `me.chase_min_move_pct` must come with it.
- The output field is `journal`, not `reasoning`: first person, 1-2 sentences, cites a number from the input. It is stored and read back to the same person tomorrow as `my_journal`.
- **Two volatility numbers exist and mean different things.** The market block's `volatility` is the latest bar's intraday range; `vol_regime` comes from the close-to-close σ over the 30-day window (`core/analytics/market_stats.py`). Any prompt referencing either must say which one.

## Persona Homes (plan 019 stage 1)
- `simulation/personas/` holds the prompt material of the ledgered crowd as files, one folder per person: `_common.md` (rules for everyone), `_tasks/{decide,talk,reflect,onboard}.md`, `archetypes/<archetype>/base.md` (tendencies in prose plus the hard caps — never predicates), `archetypes/<archetype>/subtypes/<name>.md` (21 sub-types), and `<population>/<CODE>/{persona.yaml, card.md, voice.md}`. The yaml contract is `core/domain/persona_home.py::PersonaSpec`; reading the files is `ai/services/crowd/persona_homes.py` (prompt modules stay pure); `simulation/persona_stack.py` assembles the six layers shared → archetype → sub-type → card → beliefs → voice plus one task prompt.
- **The folder is the source of a person.** `main.py personas-sync` upserts it into `personas`; edit the folder, never the row. `btc-v1` folders are generated from the RNG-stream builder and must stay byte-equal to it (`scripts/mint_persona_homes.py`, pinned by `tests/unit_tests/crowd/test_persona_homes.py`); `btc-v2` (38 people, three whales) is minted from the folders with per-person seeds. Cards are reviewed prose: the `onboard` task drafts one, a person approves it.
- Since stage 3 the stack (`_common.md` → `base.md` → sub-type → `card.md` → beliefs → `voice.md` + `_tasks/decide.md`) is the live prompt for every folder-minted person with a `sizes` table; `persona_prompts.py` stays the prompt of `btc-v1` and the frozen reference of the audit's rule table (`ai/evaluation/checklist_audit.py`). `_tasks/decide.md` fixes the evidence form (`value` for a number from a named field, `quote` for words copied verbatim from a named page or post); the validator forgives form slips, never substance.

- Stage 5: `_tasks/talk.md` is the evening group round's task (`build_talk_user_prompt`: `me`, `group`, `thread`, `my_decision_today`, `market`); the `decide` input's `feed` block is filled from the social graph (`core/crowd/messages.py`), never from the census lines, and `me.bored` is set when `days_since_trade` passed `patience_days`.
- Stage 6: `_tasks/reflect.md` is the Sunday task (`build_reflect_user_prompt`: `me`, `my_experience`, `my_beliefs`, `my_journal`, `week`); its `from_facts` contract is what `beliefs_grounded` checks. The `decide` input's `my_experience` block is the ledger's facts (`core/crowd/experience.py`), `null` for a person without history, and the stack's beliefs layer is the person's newest `persona_beliefs` rows.

## Crowd Analyst Prompt (plan 015 follow-up)
- `crowd_analyst_prompt.py` is the only narrator in the pipeline. It receives the ledger's numbers and one-line headlines (never full newspaper text, never a prior narrative) and returns six prose/list fields. **It may not write a number that is not in its input, may not call a direction, and may not produce a probability, target or forecast.** `watch_tomorrow` items are conditions ("if X, trigger Y fires, Z dollars move"), never predictions. The disclaimer is pinned by the service to the fixed text `"Simulated analysis only. Not financial advice."`.
