# Golden sets

Fixed question sets for measuring Kirke before and after a change.

| File | Langfuse dataset | What it measures |
| --- | --- | --- |
| `kirke_studio_golden_v1.yaml` | `kirke-studio-golden-v1` | Kirke Studio chat: one question per path (direct tools, KZAI, desks, web, research, Treg, links) |

The older `evals/tier_sizing.yaml` measures only the old chat agent's answer size.

## Scoring

Market data changes every day, so a case is not scored on the number in the answer. Each case gets four scores:

- **route**: every tool group in `expected.must_call` was called (any tool in a group counts) and nothing in `expected.must_not_call` was. 0 or 1, from the turn's tool calls.
- **cost**: the turn's total USD is at or under `max_usd`. 0 or 1.
- **sourcing**: every number in the answer carries an evidence id (`E12`) or a link. 0 or 1.
- **quality**: a Haiku judge scores the answer 1 to 5 against the case's `rubric`.

A case passes when route, cost and sourcing are 1 and quality is at least 3. One full run with Sonnet costs about $1 to $1.5.

## Upload to Langfuse

```
cd kirke
python datasets/upload_langfuse.py datasets/golden/kirke_studio_golden_v1.yaml
```

It reads `KIRKE_LANGFUSE_PUBLIC_KEY`, `KIRKE_LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL`. Item ids are the case ids, so running it again updates the items instead of adding copies. To change a set, edit the YAML, bump `version` (or make a `v2` file for a breaking change) and upload again.
