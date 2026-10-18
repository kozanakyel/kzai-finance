# Moving the crowd to Claude: the trial before the switch

**Date:** 2026-10-08 · **Status:** trial run on 2026-10-08 over 10-04 → 10-06; the 17 Groq
people moved to Haiku 5.5 that day. A 13-day all-Haiku replay ran on 2026-10-18 (results
below) and the remaining 21 OpenAI people moved the same day: every btc-v2 person is on
`anthropic:claude-haiku-5-5`. The record keeps counting from 2026-10-04 (owner decision).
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

The script reads the stored days and needs the key. It runs on the cron host or a local
machine with `.env`, or from a cloud session on a local copy of production
(`docs/CLOUD_SESSIONS.md`; the pull also copies the plan 019 tables a btc-v2 replay reads):

```bash
python scripts/crowd_mirror_via_https.py pull --population btc-v2 --reset   # cloud session only
python scripts/model_trial.py --from 2026-10-04 --to 2026-10-06 \
    --persona-model anthropic:claude-haiku-5-5 --effort low \
    --analyst-models anthropic:claude-haiku-5-5,anthropic:claude-sonnet-5-5 \
    --out model-trial
```

The day that just closed is still `live` (`core/crowd/calendar.py`): replayed, it would search
the web instead of reading the stored searches, so the script skips it.

Each day is replayed on its own from production's record (wallets, beliefs, messages,
stored searches), every person on Haiku. **Nothing is written**: writes stay in memory, as
in `scripts/agency_gate.py`. The market block is the one the stored run recorded: the daily
run re-upserts a rolling window of `prices`, so a stored day's close moves after its run
(10-05: 85,798.51 at the run, 85,748.95 now; 9-29 moved by 10.81 between the 10-06 run and
today), and a block rebuilt from today's rows revalues every wallet. With it pinned, Round A
people see exactly the input the production model saw (`same_input`, 5/5 on every day), so
their rows compare like for like. Round B reads Round A's posts, so its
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

## Results, 2026-10-08

btc-v2, 10-04 → 10-06 (every stored replayable day; 10-07 was still live), every person on
`anthropic:claude-haiku-5-5` at effort `low`, concurrency 10, from a cloud session on the
mirrored copy. Total spend $0.18 for the measured run.

| | 10-04 prod · Haiku | 10-05 prod · Haiku | 10-06 prod · Haiku |
| :--- | :--- | :--- | :--- |
| verdict | bullish · bullish | bearish · **neutral** | bearish · **neutral** |
| net flow (USD) | +715,352 · +478,836 | −189,047 · +74,046 | −135,197 · −56,477 |
| heads B/S/H | 13/4/21 · 12/5/21 | 8/8/22 · 15/3/20 | 6/3/29 · 8/2/28 |
| asked · failed · ungrounded | 25·0·0 · 25·0·0 | 32·1·0 · 32·0·0 | 33·0·0 · 33·0·0 |
| belief balance | 0.6695 · 0.551 | 0.5054 · 0.1298 | 0.0158 · 0.0079 |
| cohorts unanimous | 2/6 · 2/6 | 2/6 · **4/6** | 2/6 · **4/6** |
| heavy conviction (asked) | 13 · 4 | 9 · 8 | 4 · 1 |
| same input · of those, same action | 15 · 10 | 20 · 13 | 22 · 16 |
| run cost, personas + evening (USD) | 0.0612 · 0.0243 | 0.0579 · 0.0338 | 0.0617 · 0.0334 |
| mean · max persona latency (s) | 5.9 · 10.5 / 4.7 · 6.7 | 5.5 · 10.5 / 4.4 · 6.2 | 6.1 · 12.8 / 4.1 · 5.6 |

Against the five questions:

1. **Failures: pass.** 0 failed and 0 ungrounded in 90 Haiku decisions; production had one
   failure in the same days (FOMO-08 on 10-05, an empty JSON answer). No repair turn was needed
   (an earlier run on unpinned prices needed three, all repaired). The evening round dropped two
   group messages in the three days at the number check (`number 0.09 is not in the input`).
2. **Cohorts: the open question.** Unanimous cohorts rose from 2/6 to 4/6 on two of three days,
   Haiku bets less heavily, and it sells less: the verdict moved from bearish to neutral on
   both days the crowd sold. The difference is the model, not sampling: two Haiku runs of 10-04
   on identical inputs agreed on 15/15 actions (13/15 reads), against 10/15 with production.
   The 10-06 verdict sits near the margin (a run on the revised prices came out bearish).
3. **Voice: holds.** Journals and posts stay in character (FOMO posts in capitals, the whales
   speak in tranches and bands, speculators in breakouts and stops) and cite more of their
   own numbers (close, entry, stop level) than production's; journals run ~160 characters
   against ~110.
4. **Analyst: both usable.** On the same stored runs both name the book's short
   inventory and `longs_exposed`, and give `watch_tomorrow` as shock levels with seller counts and
   dollars. On 10-06 Haiku also flagged that a short book after a net-sell day is not explained
   by the input. Haiku (effort `medium` from `CROWD_ANALYST_CONFIG`) thinks long: 5.5–7.9K output
   tokens and 26–35 s a note, under the 10K cap; Sonnet takes 1.1–1.3K tokens and 9–10 s and
   reads tighter.
5. **Cost and rate limits: far under budget.** Personas plus the evening round on Haiku cost
   ~$0.031 a day (production's mix: ~$0.060), about $0.9 per 30 days; the analyst is ~$0.004 a
   day on Haiku and ~$0.024 on Sonnet ($0.12 / $0.73 per 30 days). Haiku crowd with a Sonnet
   analyst is ~$1.7 a month, under 2% of the credit. No 429 at concurrency 10. Not exercised: the
   Sunday reflection (10-04 was the population's first day, so nobody had facts to reflect on).

### Mixed run: only the 17 Groq people on Haiku (`--swap-provider groq`)

The other 21 kept their OpenAI models and were asked again, which measures what a re-run of
production's own models does on identical input. $0.15, 0 failed, 0 ungrounded, no 429.

| | 10-04 | 10-05 | 10-06 |
| :--- | :--- | :--- | :--- |
| verdict, prod → mixed | bullish → bullish | bearish → **bullish** | bearish → **neutral** |
| net flow (USD) | +715,352 → +463,943 | −189,047 → +192,686 | −135,197 → −5,842 |
| of it, Groq → Haiku people | +411,584 → +249,207 | −184,640 → +86,147 | +7,065 → +32,920 |
| of it, OpenAI people re-asked | +303,768 → +214,735 | −22,409 → +88,536 | +46,087 → +149,587 |
| cohorts unanimous | 2/6 → 3/6 | 2/6 → 3/6 | 2/6 → 2/6 |
| run cost (USD) | 0.0612 → 0.0422 | 0.0579 → 0.0534 | 0.0617 → 0.0512 |

On identical input, the OpenAI people repeat their production action 27/32 times (84%); the
people moved from Groq to Haiku repeat it 16/25 (64%). Haiku is a different trader, but the
verdict is fragile without it: on 10-06 the re-asked OpenAI people alone moved the net flow by
+103K, more than the Haiku swap did. A verdict one re-run can flip is the margin's question,
not the model's. Keeping two model families holds unanimity near production (≤ 3/6, against
4/6 with everyone on Haiku). The 17 people cost about the same on Haiku as on Groq ($0.038 vs
$0.045 over the three days).

## Results, 2026-10-18: all 38 people on Haiku, 13 days

btc-v2, 10-04 → 10-16 (every replayable day; 10-17 was still live), every person on
`anthropic:claude-haiku-5-5` at effort `low`, no analyst calls, concurrency 10, from a cloud
session on the mirrored copy. $0.47 for the run, nothing stored.

| date | production | all Haiku | next-day close |
| :--- | :--- | :--- | ---: |
| 10-04 | bullish | bullish | −0.88% |
| 10-05 | bearish | neutral | −0.23% |
| 10-06 | bearish | neutral | −2.66% |
| 10-07 | neutral | neutral | −1.90% |
| 10-08 | bearish | bearish | +1.04% |
| 10-09 | bullish | bullish | +0.44% |
| 10-10 | bullish | neutral | +0.93% |
| 10-11 | neutral | neutral | −2.32% |
| 10-12 | bearish | bearish | +1.66% |
| 10-13 | neutral | neutral | −1.85% |
| 10-14 | bearish | bearish | +0.68% |
| 10-15 | bullish | bullish | −0.76% |
| 10-16 | bullish | neutral | +0.05% |

| | production | all Haiku |
| :--- | ---: | ---: |
| verdict hits, ±1% band (n=13) | 1 | 3 |
| always-neutral baseline | 7 | 7 |
| verdicts bullish / bearish / neutral | 5 / 5 / 3 | 3 / 3 / 7 |
| sell heads, all days | 53 | 54 |
| buy heads, all days | 135 | 125 |
| failed · ungrounded answers | 2 · 5 | 0 · 0 |
| cohorts unanimous, 10-04 → 10-08 (four model families) | 12/30 | 20/30 |
| cohorts unanimous, 10-09 → 10-16 (production already half Haiku) | 18/48 | 16/48 |
| persona cost, 13 days | $0.58 | $0.39 |

Same person, same day, same input (Round A and every person whose input hash matched),
share of identical actions:

| production model → Haiku | same action |
| :--- | ---: |
| Haiku → Haiku (the re-run noise floor) | 76/85 (89%) |
| gpt-5-nano → Haiku | 57/64 (89%) |
| gpt-oss-20b → Haiku | 16/19 (84%) |
| gpt-5-mini → Haiku | 74/94 (79%) |
| gpt-oss-120b → Haiku | 8/14 (57%) |

By archetype, asked on both sides, trade share and sell share, production → Haiku: cautious
6% → 5% and 5% → 5%; FOMO 80% → 91% and 14% → 13%; panic 26% → 31% and 17% → 20%;
speculator 19% → 15% and 8% → 8%; methodical 41% → 21% and 3% → 6%; whale 65% → 39% and
3% → 0%.

Reading:

1. **Selling is personality, not model.** The same people sold as often on Haiku (54 heads
   against 53). The three-day result that "Haiku sells less" did not hold over 13 days.
2. **Buying moved with the model for two archetypes.** Methodical investors and whales on
   gpt-5-mini bought far more readily; that buying was most of production's bullish flow.
   With it gone the net flow sits closer to zero and seven of thirteen days are neutral.
3. **No edge either way.** Haiku's extra hits all come from saying neutral more often;
   neither crowd beats always-neutral (7/13).
4. **Diversity held against the current mix.** Unanimity rose only against the four-family
   crowd of the first days; against production's Haiku + OpenAI mix it did not.
5. **Reliability and cost improve.** No failed or ungrounded answer, a third less persona spend.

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
measured numbers (above) replace this table: an asked person's calls came to ~4K input and
~0.9K output tokens in all, so the real cost is about a seventh of this estimate.

## The switch, if the trial passes

One reviewed diff: `model: anthropic:claude-haiku-5-5` in each `btc-v2/*/persona.yaml`, then
`main.py personas-sync --apply`, plus `CROWD_ANALYST_CONFIG` on the chosen analyst model, plus
`ANTHROPIC_API_KEY` in the cron host's environment. The newspaper and sentiment calls
(gpt-5-mini, OpenAI) are not part of this trial.
