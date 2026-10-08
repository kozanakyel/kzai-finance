# Moving the crowd to Claude: the trial before the switch

**Date:** 2026-10-08 · **Status:** trial harness built, not yet run (needs a key in the
running environment); production is unchanged.
**Question from the owner:** the Anthropic account comes with $100 of API credit a month.
Can every persona run on Claude Haiku 5.5, and the analyst note on Haiku or Sonnet 5.5,
so the crowd leaves Groq (and most of OpenAI) without losing quality?

## What exists now

| Piece | Where |
| :--- | :--- |
| `AnthropicService`: chat, tool turns, streaming over the Messages API | `infra/llm/anthropic_service.py` |
| `anthropic:<model>` as a persona pool entry (effort `low`, thinking on, 2× the persona token cap) | `AI_SETTINGS.persona_config` |
| The analyst on any `openai:` / `anthropic:` model, same system prompt | `AI_SETTINGS.analyst_config` |
| Prices `anthropic:claude-haiku-5-5` (0.10 / 0.50) and `anthropic:claude-sonnet-5-5` (2.00 / 10.00) per M tokens | `ai/config/crowd_config.py` |
| The trial | `scripts/model_trial.py` |

Nothing reads these unless asked: every `persona.yaml` still names its Groq or OpenAI
model, and `CROWD_ANALYST_CONFIG` is still gpt-5-mini.

## Running the trial

The script needs the production database (the replay reads the stored day) and the key,
so it runs where both are: the cron host, or a local machine with `.env`.

```bash
python scripts/model_trial.py --from 2026-10-05 --to 2026-10-07 \
    --persona-model anthropic:claude-haiku-5-5 --effort low \
    --analyst-models anthropic:claude-haiku-5-5,anthropic:claude-sonnet-5-5 \
    --out model-trial
```

Each day is replayed on its own from production's record (wallets, beliefs, messages,
stored searches), every person on Haiku. **Nothing is written**: writes stay in memory, as
in `scripts/agency_gate.py`. Round A people see exactly the input the production model saw
(`same_input`), so their rows compare like for like. Round B reads Round A's posts, so its
inputs drift once Round A answers differently. The analyst runs once per model on the
**stored** production run, so all three notes explain the same numbers.

Output: `model-trial/<date>.json` (every person side by side: action, read, conviction,
grounding, tokens, cost, latency, journal) and `model-trial/summary.md`.

## What decides the switch

1. **Failures:** `failed` and `ungrounded` on Haiku no higher than production. The validator
   is unchanged, so an answer that invents evidence is still a flagged HOLD.
2. **Cohorts stay populations:** `cohorts unanimous` should not rise. One model for everyone
   is the risk here; the 2026-09-18 note found that the four model families agreed anyway,
   so the per-person inputs should still carry the difference.
3. **Voice:** read the journals and posts in the JSON side by side. Each person should still
   sound like their `card.md` / `voice.md`.
4. **Analyst:** Haiku vs Sonnet vs the stored gpt-5-mini note, on the same numbers. Does it
   name the market maker's position and the trap side correctly? Does `watch_tomorrow` give
   concrete levels?
5. **Cost and rate limits:** read the measured spend off the summary. A 429 shows up as a
   failed person, not a crash.

## Budget, estimated before measuring

A day is at most 38 decisions × up to 5 tool turns (+1 repair), about 12 evening messages,
the analyst, and on Sundays up to 38 reflections. Typical days are 100–200 requests.
Assuming ~8K input and ~1.5K output tokens per persona turn at effort `low`:

| Setup | Per day | Per 30 days |
| :--- | ---: | ---: |
| Personas on Haiku 5.5 (~150 turns) | ~$0.23 | ~$7 |
| Analyst on Sonnet 5.5 (~12K in / 3K out) | ~$0.05 | ~$1.6 |
| Analyst on Haiku 5.5 | ~$0.003 | ~$0.1 |
| Personas on Sonnet 5.5 (for reference) | ~$4.6 | ~$140, over the credit |

Haiku personas with a Sonnet analyst come to about a tenth of the monthly credit. The trial's
measured numbers replace this table.

## The switch, if the trial passes

One reviewed diff: `model: anthropic:claude-haiku-5-5` in each `btc-v2/*/persona.yaml`, then
`main.py personas-sync --apply`, plus `CROWD_ANALYST_CONFIG` on the chosen analyst model, plus
`ANTHROPIC_API_KEY` in the cron host's environment. The newspaper and sentiment calls
(gpt-5-mini, OpenAI) are not part of this trial.
