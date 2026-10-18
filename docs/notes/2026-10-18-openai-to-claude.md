# The daily OpenAI calls move to Claude

**Date:** 2026-10-18 · **Status:** switched on the branch that carries this note; the OpenAI
adapter, its web-search method and `_search_openai_web` stay in the repo, unrouted.
**Question from the owner:** move every OpenAI LLM call and the OpenAI web search to
Anthropic; pick the models by measurement; keep the OpenAI code for later.

## What changed

| Call | Before | After |
| :--- | :--- | :--- |
| Newspaper queries | gpt-5-mini | Haiku 5.5, effort `low` |
| Newspaper digest | gpt-5-mini | Haiku 5.5, effort `low` |
| Sentiment | gpt-5-mini, `sentiment_prompt.py` | Sonnet 5.5, effort `medium`, `newspaper_sentiment_prompt.py` |
| Web-search fallback (market, regulatory, technical) | OpenAI web search, gpt-5-mini | Claude web search, Haiku 5.5 `low`, `web_search_20250305`, 3 searches |
| Persona onboarding (manual) | gpt-5-mini | Sonnet 5.5, effort `medium` (not measured; runs once per person) |

Personas (Haiku 5.5) and the analyst (Sonnet 5.5) were already on Claude. The daily run no
longer needs `OPENAI_API_KEY`: `NewspaperAgent` builds its OpenAI client only on first use.

All trials below ran from a cloud session on the mirrored copy of production
(`scripts/crowd_mirror_via_https.py pull`), on the stored inputs of 2026-10-08 → 10-17,
and wrote nothing. Total spend about $9.

## The chat calls, unchanged prompts (10 days)

| Call | Setup | Latency | $/call | Result |
| :--- | :--- | ---: | ---: | :--- |
| Queries | gpt-5-mini | 12.1 s | 0.0026 | 10/10 complete |
| Queries | Haiku low | 1.7 s | 0.0004 | 10/10 complete |
| Digest | gpt-5-mini | 21.2 s | 0.0070 | 99.5% of numbers in the sources |
| Digest | Haiku low | 8.5 s | 0.0025 | 96.8%; stored production digests 97.6% |
| Digest | Haiku medium | 12.3 s | 0.0029 | 97.0%, JSON fenced on 7/10 days |
| Digest | Sonnet medium | 7.9 s | 0.0422 | 95.8% |

"Numbers in the sources" ignores sign: Claude writes an outflow as `-$484.9M` where the
source says "484.9 million". What still does not match is rounding and ranges.

## Sentiment: effort, then the prompt

Each day scored twice; stability is the mean |run 1 − run 2| over the five fields.

| Setup, old prompt | Valid | Stability | Shift vs stored (trader, asset, overall) |
| :--- | ---: | ---: | :--- |
| gpt-5-mini | 20/20 | 0.112 | 0.00, +0.04, +0.04 |
| Haiku low | 20/20 | 0.038 | −0.20, −0.32, −0.04 |
| Haiku high | 20/20 | 0.054 | −0.19, −0.27, −0.10 |
| Haiku max | 4/20 | | thinking spent the 16K budget |
| Sonnet medium | 20/20 | 0.015 | −0.15, −0.23, −0.04 |
| Sonnet high | 20/20 | 0.022 | −0.16, −0.23, −0.04 |

On 2026-10-09 ($729M ETF outflows, a denied ETF, 17,733 government BTC to Coinbase)
gpt-5-mini scored the asset +0.3 by filing the outflows under trader and only the whale
accumulation under bitcoin, which the old prompt allowed. The prompt was the problem:
no rule for price action, ETF flows in two fields, no size anchors, no empty-aspect rule.

The new prompt (`ai/prompts/crypto/newspaper_sentiment_prompt.py`) lists the items, gives
each exactly one aspect, judges each aspect on an anchored scale, does not score the
price, sets an empty aspect to 0.0, and fixes the output format. It takes the asset and
symbol, so it scores any asset.

| Prompt | Cross-model spread (gpt, Haiku low, Sonnet) | on the asset field | gpt-5-mini stability | Sonnet stability | gpt-5-mini mean overall |
| :--- | ---: | ---: | ---: | ---: | ---: |
| old | 0.201 | 0.37 | 0.112 | 0.015 | −0.22 |
| count-and-map (dropped) | 0.189 | 0.07 | 0.114 | 0.076 | −0.31 |
| final | 0.137 | 0.06 | 0.062 | 0.033 | −0.29 |

The count-and-map version summed signed item magnitudes through a fixed table; one item
more or less moved a score by 0.15, so it was replaced by the anchored scale. With the
final prompt the models agree and the "Claude is more bearish" shift is gone: every model
averages about −0.29. All 80 final answers were strict JSON.

## Output format

The old sentiment example held real line breaks inside its JSON string, and Haiku copied
them (10 of 30 answers). `core/llm/json_text.py::parse_json_object` now accepts control
characters inside strings and fenced or prose-wrapped JSON, and both prompts now state the
format exactly (one object, keys in order, one-line strings, four worked examples for
sentiment, one for the digest).

| Digest, Haiku low | Strict JSON | Numbers in the sources | Example phrases leaked |
| :--- | ---: | ---: | ---: |
| old prompt | 8/10 | 96.8% | |
| exact-format prompt (20 runs) | 20/20 | 98.0% | 0 |

The query prompt already forbade fences; Haiku returned all six queries strictly on 10/10.

## Web search fallback (9 stored queries, 3 sections × 3 days)

| Setup | Searches | Cited sources | Latency | $/query |
| :--- | ---: | ---: | ---: | ---: |
| OpenAI gpt-5-mini web (old fallback) | 2.7 | 6.0 | 42.8 s | 0.038 |
| Haiku 5.5 low, `web_search_20250305` | 3.0 | 14.9 | 18.0 s | 0.035 |
| Haiku 5.5 medium, `web_search_20250305` | 3.0 | 16.3 | 26.0 s | 0.036 |
| Sonnet 5.5 medium, `web_search_20250305` | 2.6 | 16.4 | 25.2 s | 0.122 |
| Sonnet 5.5 medium, `web_search_20260209` | 3.0 | 0 | 26.3 s | 0.120 |

Haiku with `web_search_20260209` errored on every search. Sonnet's dynamic-filtering tool
answered without citation fields. Every answer passed the agent's usability check; Claude's
answers state their data gaps first.

## Live check after the switch

Through the real code paths on 2026-10-17: queries 1.9 s (six present), digest 4.6 s (6/6
sections), sentiment 4.0 s (explanation in the new one-line format), Claude web search
22.9 s (3 searches, 12 sources, usable). No OpenAI client was built.

## Cost

The daily calls go from about $0.013 to about $0.018 (about $0.54 a month): Sonnet
sentiment ($0.015) costs more than gpt-5-mini did ($0.003); Haiku queries ($0.0004) and
digest ($0.0024) cost less than before ($0.0026, $0.0070). The fallback runs only when
a primary route fails (never since 2026-09-21). Well under the monthly credit.
