# Plan 018 — FOMO: a price move to chase, a reason to sell, thresholds of their own

**Status:** agreed and implemented 2026-09-30 for the FOMO cohort only. The other five
archetypes keep shared thresholds until the FOMO change has been read on live days;
they follow the same pattern next (Layer A of the heterogeneity note).

**Context.** On 2026-09-28 and 09-29 the crowd returned 36 HOLD and a neutral verdict.
No call had failed (`n_fallback = 0`). Two things were true at once:

1. **The nine FOMO traders answered BUY every day and could not pay.** Their
   `momentum_chase` trigger fired on `sentiment.trader > +0.4` *alone*, and trader
   sentiment sat at +0.6 to +0.75 from 09-18 on, so they bought 75-85% of whatever
   cash was left on flat and red days alike: $761,930 → $182,637 → $45,229 → … → $26
   (12.48 BTC, 100% of the cohort's equity). From 09-28 every order was under the
   ledger's $5 minimum (`core/crowd/ledger.py::MIN_ORDER_USD`) and was stored as a HOLD
   order — the head count showed 36 HOLD, the truth was 27 HOLD + 9 unfilled BUYs.
2. **They had no reason to sell.** The only FOMO exit was `capitulation` (underwater
   past loss tolerance on a < -2% day); at +4% nothing could fire. With the rest of
   the crowd inside their own thresholds on a sideways tape, the day's net flow was $0.

All nine members also fired on the same numbers every day — the cohort-unanimity
problem from the 2026-09-18 heterogeneity note, at its most extreme.

## Changes

| # | Change | Where |
| :-- | :-- | :-- |
| A | `momentum_chase`: mood needs a price move — `sentiment.trader > me.chase_sentiment AND price_change_24h_pct > me.chase_min_move_pct` (the `> +3%` and retail-chatter arms stay) | `ai/prompts/simulation/persona_prompts.py` |
| B | New `take_profit` trigger, priority 2 (after `capitulation`, before the chase): `btc_units > 0 AND unrealized_pnl_pct >= me.take_profit_pct AND price_change_24h_pct <= 0` → SELL 20-50% of holdings. `24h <= 0` keeps it disjoint from the chase, which needs `24h > chase_min_move_pct >= 0` | prompt |
| C | Per-person thresholds, drawn uniformly per member: `chase_sentiment` 0.3-0.7, `chase_min_move_pct` 0-1.5, `take_profit_pct` 3-10, `max_buy_pct` 40-90. Template ranges in `ArchetypeTemplate.trigger_traits`; `trigger_traits_for()` draws them on a per-person seed so the main stream (wallets, models, reads) is unchanged; they travel in `persona.traits` and the payload copies them into `me` | `ai/config/crowd_config.py`, `ai/services/crowd/population_builder.py`, `ai/chains/crowd_simulation_chain.py` |
| D | `max_buy_pct` is enforced, not only prompted: `core/crowd/ledger.py::personal_spec` tightens the archetype cap (never loosens it) | `core/crowd/ledger.py`, chain |
| E | A trade the ledger cannot fill is now a run warning ("N BUY/SELL decision(s) could not be filled …"), so the head count no longer hides it | chain |
| F | Backfill for an existing population: `scripts/backfill_persona_traits.py` adds only the missing keys (dry run by default, `--apply` to write) | `scripts/` |

The verdict rule is unchanged. A profit-taking day is net selling, so it can read
bearish — the verdict measures which way the crowd's money moved, not its mood. At
~$10.5M crowd equity the ±1% margin is ~$105k; the FOMO cohort's 12.48 BTC is ~$1.04M.

## Re-running 2026-09-28 … 09-30

The stored rows for those days are not rewritten (`crowd_runs` / `persona_days` are
append-only). After the change the days are run again: 09-28 and 09-29 as
`mode=replay` (`python main.py crowd --replay-from 2026-09-28 --replay-to 2026-09-29`),
09-30 — still today when this was done — as a second `live` run (`--date 2026-09-30`).
The newest run of a day is the one every reader uses (state carry-forward, app, API,
evaluator: `latest_run_per_day`), so the re-runs become the record and the original
rows stay as evidence.

**Disclosure.** Replays re-read the paper stored on each day, so no later information
enters the inputs. The *rule* was changed after the neutral days were seen; those three
days are therefore not out-of-sample and the record must say so wherever they are scored.
