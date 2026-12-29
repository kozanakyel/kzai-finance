# Held-out nights: the rule (threshold approved 29 Dec 2026)

Written before any new answer, for story 79.

- **Approved by the owner on 29 Dec 2026:** T = 10 points for the corrected gap, read as continue, stop or unclear.
- **Proposed with it, not approved one by one:** the wording of the purpose, the missing-answer rule with its 5% limit,
  and adding no nights after an unclear result. They are to be confirmed with the experiment.
- **Not approved:** the experiment and its budget. No model call is made before that, and the lock file is written then.

**Purpose (proposed).** One claim, tested once: with the frozen `020` texts, the same wallet and an empty diary, people
of the same role choose differently from each other by more than one odd person could explain. It says
nothing about markets, forecasts, real investors, or which people are different.

**Measure.** The corrected gap of `exam/within_roles.py` for BUY, HOLD or SELL: 38 people, 20 unused nights,
each asked twice. Each role gets its own gap (two people against one person asked twice), then the roles are
averaged by their number of people, the same weight in both terms.

**Threshold.** T = 10 points. One person who always does something else, in a role that otherwise
agrees, adds 2/38 = 5.3 points, in a role of any size. So 5 points can be passed by one person; 10 needs
about two people's worth.

| Verdict | When | What it means |
|---|---|---|
| Continue | the whole 95% t interval over nights is above T | the claim stands; next experiments may build on it |
| Stop | the whole interval is below T | people of one role are treated as one voice, even if the gap is above 0 |
| Unclear | the interval touches T, or the missing rule says so | no claim, and no nights added; a new test needs a new approval |

An interval cannot be on both sides of T, so exactly one row holds.

**Missing answers (proposed).** A failed or expired request is sent once more, as in Pilot A. After that:

1. A person counts on a night only with both answers valid, in both terms or in neither.
2. Role weights stay those of the 38 people.
3. A night where a role has fewer than two such people leaves the estimate, but not the bounds of rule 4.
4. The verdict is read again with the missing answers filled in the lowest and the highest way. If it changes: unclear.
5. More than 5% missing in one run: unclear.

**Reported without a rule.** The gap of each role, with no claim for the roles of three people; the number
without each role and without each person; the shuffle test; the pair-weighted and equal-weighted numbers; the published measure;
tomorrow's answer; the correlation between consecutive nights.

## What the rule costs

Simulated from the answers of Pilots A and E, 20 nights, 4,000 experiments a row (`results/decision_rule.json`).
The interval is about 3 points to each side.

| True gap | T = 5: continue / stop / unclear | T = 10: continue / stop / unclear |
|---|---|---|
| 0 | 0% / 95% / 5% | 0% / 100% / 0% |
| 2.5 | 0% / 43% / 57% | 0% / 100% / 0% |
| 5 | 2% / 3% / 95% | 0% / 91% / 9% |
| 7.5 | 35% / 0% / 65% | 0% / 36% / 64% |
| 10 | 88% / 0% / 12% | 2% / 3% / 95% |
| 12.5 | 100% / 0% / 0% | 34% / 0% / 66% |
| 15 | 100% / 0% / 0% | 86% / 0% / 14% |
| 20 | 100% / 0% / 0% | 100% / 0% / 0% |

At the size seen in the pilots (24.3 and 21.7) both thresholds say continue in practically every experiment. The
price of T = 10 is a real gap between about 7 and 14 points, which would often stay unclear; for T = 5 that zone is about
2 to 9 points. A real gap exactly at T is called wrongly about 2 to 3 times in 100 on each side.

**Limits.** The 20 unused nights lie between and around the 10 pilot nights, in the same falling market, so this
tests repeatability and not another market. The interval speaks for nights like these and for these 38 people, not for
new people. If neighbouring nights move together the interval is too narrow; ten pilot nights are too few to tell.
