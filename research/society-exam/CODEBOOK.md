# Codebook: why a HOLD was a HOLD

Unit: one person, one night, action HOLD, own decision. Read the night's journal and plan.
Give **one** label: the reason the person gives for not trading tonight. The journal outranks
the plan. The view on the market ("I lean lower") is not a reason by itself.

| Label | Give it when | Example |
|---|---|---|
| `no_loss_sale` | They keep the coins because selling now would be a loss | "sell nothing under 86512.98" |
| `leader` | The person or room they follow did not move | "FOMO-03 has no new line to copy" |
| `schedule` | Their own calendar, band, policy, system or running orders decide | "the band gives no order until Sunday" |
| `news` | They wait for a document, decision, data print or named cause | "nothing filed names bitcoin" |
| `level` | They wait for a price or indicator to reach a value | "if it closes above 61271" |
| `restraint` | They only report keeping their hands off, with no condition | "I put the phone face down" |
| `no_cash` | They want to buy but have no money | none seen so far |

When two fit: the first in the table wins only if the journal states it; a price condition that
appears only in the plan gives `level` when the journal states no other reason.

A stated reason is what the person wrote. It is not proof of what caused the decision.

## Readings

- `reader`: labels made by Claude (Opus 5.6) while reading each note. The person code was hidden.
- `rules`: the regular expressions in `exam/hold_reasons.py`.
- Set `build` (100 notes) was read before the rules were written, so agreement there is flattering.
- Set `check` (50 other notes) was labelled before the rules ran on it. **Only this agreement counts.**

Both readings come from the same author. An outside reader would be a stronger test.
