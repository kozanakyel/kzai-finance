# Evaluation of outside feedback on the 2026-09-18 analyst email

**Date:** 2026-09-18 · **Status:** evaluation only, no code changed.
**What was reviewed:** the owner sent the day's result email (the analyst note for
2026-09-18, population `btc-v1`) to another language model and asked for a critique.
The reviewer saw the email only, not the code or the schema. Each of its points is
checked below against `core/crowd/aggregate.py`, `ai/evaluation/crowd_record.py`,
`ai/prompts/simulation/crowd_analyst_prompt.py` and the stored run row.

The day, from the row: close 80,836.9; buy $997,097, sell $67,584, net +$929,513 on
$10.25M equity = flow ratio **+9.07%**; heads 14 / 11 / 11; headcount herding 0.083;
capital herding 0.873; MM inventory −11.49 BTC; trap side `shorts_exposed`; forced
flow −5%: $307k / 5 sellers, −3%: none, +3% and +5%: $209k / 17 buyers.

## Verdict on each point

| # | Reviewer's claim | Check | Verdict |
| :--- | :--- | :--- | :--- |
| 1 | "Bullish by a margin of only 1%, so conviction is low" | `verdict_margin` is the **threshold**, not the lead. Net flow was 9.07% of equity, nine times the margin. | **Misread**, caused by the email printing `margin 0.01` next to the verdict without the flow ratio. The fix is presentation: print the ratio and the multiple. |
| 2 | "Capital herding 0.873 is high because the big pools (methodical $3.08M, whale $3.62M) held" | `capital_herding = (buy − sell) / gross`, computed over **money that traded**. Holders do not enter it. 0.873 means 87% of the dollars that moved were buys. Heads split 14/11 because 11 cautious people sold small trims while 14 FOMO/spec bought 70–80% of cash. | **Wrong, and the error is ours**: the analyst note (gpt-5-mini) gave exactly this explanation, and the reviewer inherited it. The analyst prompt does not define either herding gauge. Highest-value fix in this note: a glossary block in the analyst input. |
| 3 | "Head consensus LOW / Capital consensus HIGH as a displayed pair" | Both numbers exist and the pair is informative. Its meaning is "few agree, but the money that moved was one-sided". | **Keep the idea, correct the meaning.** Label next to the number, never instead of it. |
| 4 | "`shorts_exposed` is the simulated book's sensitivity, not a real short squeeze; say so" | Correct. The prompt says explain-only, but the note's wording reads as a call. | **Agree.** One glossary sentence for `trap_side`. |
| 5 | "'Self-reinforcing upside' is too strong for a static matrix" | Correct. The phrase is **asked for** by the analyst prompt (`game_theory_read`: "which direction is self-reinforcing"). The matrix is one-step and conditional. | **Agree.** Change the prompt's word to "which direction forced flow points" when prompts are next edited. |
| 6 | "Make the matrix a feedback loop: flow → impact → new state → forced actions → more flow" | This is ARCHITECTURE §8 item 3, the closed loop, already on the list. Must use an internal price; the real close stays the mark for the record. | **Agree, already planned.** Order it after the heterogeneity work; a loop over 36 identical decisions amplifies the unanimity problem. |
| 7 | "Show a verdict contribution table: order flow +0.31, forced flow +0.24, market maker +0.18, sentiment +0.07, technical +0.02" | The verdict has **one input**, net flow / equity against a margin. RSI, sentiment, the MM book and the matrix contribute nothing. The suggested table is the weighted vote of the six-archetype chain that was deleted on 2026-09-18 because it produced a template verdict. | **Reject.** The transparency goal is right; the honest decomposition is **net flow by cohort** (who supplied the +$929k: FOMO, speculators, cautious −$68k). Arithmetic on stored rows, $0. |
| 8 | "Squeeze Pressure Index = forced buy capital × forced buyers × short exposure / available liquidity" | A multiplicative composite of four numbers with an undefined denominator (`available_liquidity` does not exist in the model). The post-mortem's lesson was that composites and weighted scores hide their inputs and cannot be scored. | **Reject** the index. Show the four components, which the email already does. A label rule ("17 forced buyers against a short book") is fine. |
| 9 | "Replay every day from 2024-03-01 and score at +1/+3/+7 days" | Impossible under the no-backfill rule: searches have no published-before filter, so a backdated paper is hindsight. Papers exist from 2026-08-15; replay is possible on those 33 days only, and that replay is already the experiment in the heterogeneity note. | **Reject the range, keep the method** on the stored window. |
| 10 | "Brier score and calibration" | The verdict is categorical with no probability, so there is nothing to Brier-score. Flow ratio could serve as a score and be checked for calibration once n ≥ 30 scored days. | **Later, with n.** |
| 11 | "Per-class precision (bullish / bearish / neutral)" | The evaluator prints hit rate, denominator and the verdict spread; per-class precision is a small addition. | **Agree, cheap.** |
| 12 | "Forced-buy / forced-sell prediction accuracy, squeeze precision, false squeeze rate" | The matrix is conditional, so the honest check is conditional: on days when the next close moved ≥ +3%, did the crowd's actual next-day buying match the matrix's `forced_buy_usd`? Same on the downside. That tests whether the personas follow their own stated rules under a shock, which is the matrix's only claim. | **Agree, good test.** "Squeeze precision" is not defined without a squeeze definition; skip it. |
| 13 | "RSI 51.7 is neutral, so the bullish weighting is questionable" | RSI is not in the verdict. Moot. | — |
| 14 | Its own reading: "weak bullish; capital concentrated and holding; asymmetric short-side risk if an up-move occurs" | "Weak" is wrong (flow 9× margin) and "capital holding" is the herding misread. The last clause is the right way to phrase what the matrix says. | Half right. |

## What the feedback got right that we should act on

1. **The analyst note misexplains our own metrics.** Add a glossary to the analyst
   input: `headcount_herding` = (buyers − sellers) / all heads; `capital_herding` =
   (buy − sell) / (buy + sell) over money that traded, holders excluded;
   `flow_ratio` = net flow / crowd equity, verdict fires beyond `verdict_margin`;
   `trap_side` = which side of the simulated book is sensitive to a shock, not a
   forecast; the matrix is a one-step conditional table. Replace "self-reinforcing"
   in the `game_theory_read` instruction. Prompt text only.
2. **Print magnitude next to the verdict** in the email and on the site: "net buyer,
   +9.1% of equity, 9× the ±1% margin". The word "bullish" alone is read as a
   forecast (see the verdict-reading note of the same day).
3. **Decompose net flow by cohort** in the email and on the Today page. This is the
   real "what made the verdict" table.
4. **Two evaluator additions** when the record is longer: per-class precision, and
   the conditional forced-flow check against realised ±3% / ±5% next-day moves.

## On labels (LOW / MEDIUM / HIGH) instead of numbers

Fine as a second layer, never as a replacement. Rules if we do it:

- The number stays visible next to the label, and every rate keeps its denominator.
- Each label has a written rule the reader can see: e.g. conviction = flow ratio ÷
  margin (< 2× LOW, 2–5× MEDIUM, > 5× HIGH); herding labels at fixed cut points of
  the two gauges. No label may come from a model.
- Good candidates: the two herding gauges, the flow-to-margin multiple, forced-flow
  asymmetry (buyers vs sellers at the shock). Bad candidate: the verdict word itself,
  where "net buyer / net seller / flat" would be more honest than bullish / bearish.

## What not to do

No composite indices, no weighted contribution tables, no per-persona web search,
no backdated replays. Each of these is a road the project has already walked back.

*For informational purposes only. Not financial advice.*
