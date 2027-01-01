# Society exam

Does the KZAI crowd behave like 38 different people, or like one model in 38 costumes?
This folder holds the measurement and experiment code for that question. It never touches the
live crowd: it lives outside `kzai/`, no deploy workflow reads it, and it only reads frozen exports.

What followed from the results is in `kzai/` as judgement version `020`. The pilots keep reading the
texts they were run with, from `texts/personas-2026-12-22.zip`. `python -m exam.new_version` checks the
new version on the stored nights without a model call.

| Step | What | Paid calls | State |
|---|---|---|---|
| 1 | Offline measurement on the stored record | none | done, `results/step1.json` |
| 2 | Pilot A: same wallet, with and without a life story | $2.60 | done, `results/pilot_a.json` |
| 3 | Pilot B: scorecard, optional question, true stop status | $2.67 | done, `results/pilot_b.json` |
| 4 | Pilot C: loss erased, no diary, no posts, no leader, second model | $2.23 Haiku, $2.69 DeepSeek | done, `results/pilot_c.json` |
| 5 | Pilot D: the life without the ready-made trading role | $1.37, plus $0.37 to mark the sentences | done, `results/pilot_d.json` |
| 6 | Pilot E: only the chosen direct orders go, 16 people | $1.40 | done, `results/pilot_e.json` |

The lower price is Anthropic's batch API, the higher one normal calls (`exam/costs.py`).
The budget cap for all steps together is $26; $13.32 was spent. The combined report in Turkish is
`report/pilots-a-to-e-tr.pdf`, its figures come from `exam/figures_abc.py`.

## Pilot A: the stories work

10 nights, 38 people, the same wallet and the same news for everyone, with and without the life story,
each asked twice (1,520 answers).

| | Points above repeat noise | 95% interval |
|---|---|---|
| The story changes the answer for tomorrow | 9.5 | 4.1 to 14.9 |
| People differ from each other | 13.8 | 6.0 to 21.5 |

Both intervals are entirely above zero. What people did with their money differs even more
(`results/pilot_a_after.json`). The life texts also spell out trading habits; Pilot D separates the two.

## Pilot B: what we show matters little for one night

The same 10 nights asked again with the person's own wallet and diary, one thing changed at a time
(1,995 answers). The effect counts as seen when the whole 95% interval is above zero (`locks/pilot_b.json`).

| Changed | Points above repeat noise | 95% interval | Seen |
|---|---|---|---|
| No scorecard: the answer for tomorrow | -0.9 | -2.8 to 1.0 | no |
| True stop status: buy, hold or sell | 0.4 | -1.7 to 2.4 | no |

Given the choice, 3 of 347 answers said "not my horizon". The softer question moved "unsure" from 49% to
59% and "down" from 46% to 39%; what people did with their money stayed the same. Those shares are
outside the locked rule. Diaries and memories still came from the old setup, so a longer run may differ.

## Pilot C: other people and the person's own past matter, the size of the loss does not

The same 10 nights again (1,878 Haiku answers, 860 DeepSeek Flash answers), rule in `locks/pilot_c.json`.

| Changed: buy, hold or sell | Points above repeat noise | 95% interval | Seen |
|---|---|---|---|
| FOMO-03's posts taken away, among people who saw one | 21.1 | 6.8 to 35.4 | yes |
| Diary and memories taken away, people with a loss | 10.1 | 5.5 to 14.6 | yes |
| Everyone's posts taken away | 6.0 | 1.3 to 10.6 | yes |
| Loss erased, without a diary | 0.1 | -2.9 to 3.2 | no |

On the 5 nights FOMO-03 bought, 45% of the people who saw the posts bought too, and 0% without them; on the
other 5 nights it was 6% and 9% (a split made after the result, `results/pilot_c_after.json`).

Second model, Pilot A texts: the same person takes the same action in Haiku and DeepSeek 79% of the time, two
different people 42%, one person asked twice in Haiku 87%. The person carries over by 37.6 points (33.2 to 42.1).
The answer for tomorrow depends more on the model: without a story "up" is 1% in Haiku and 20% in DeepSeek.

Limits: one-night changes, ten nights in a falling market, Bitcoin only, and no comparison with real people.

## Pilot D: most of the effect stays without the ready-made habits

Pilot A again with 1,903 ready-made trading sentences (`texts/habits.json`), the one-line label and the telling
code names taken out; 78% of the life text stays (760 answers, rule in `locks/pilot_d.json`).

| Buy, hold or sell | Points above repeat noise | 95% interval |
|---|---|---|
| Full life against no life (Pilot A) | 36.3 | 31.6 to 41.1 |
| Life without habits against no life | 27.7 | 23.7 to 31.7 |
| Full life against life without habits | 13.2 | 9.1 to 17.3 |

Panic sellers still sell (70%, 93% with the full text) and FOMO traders still buy (55%, 72%). The answer for
tomorrow does not change (0.1, -2.7 to 2.9). Limit: single past trades stay in the text, so the model may read the
habit from them; the share that stays is not a measure of character.

## Pilot E: the direct orders are not what moves them

Pilot A again with a small edit: 16 people lose the sentences that say which trade follows when something happens, and
five of them half of their label (`texts/edits.json`). 22 people keep their text and serve as a check (760 answers,
rule in `locks/pilot_e.json`).

| Buy, hold or sell | Points | 95% interval |
|---|---|---|
| Full life against edited life, 16 people | 1.1 | -4.6 to 6.8 |
| The same for the 22 unchanged people | -0.7 | -2.7 to 1.3 |
| Two people of one group beyond one person asked twice, after the edit | 18.4 | 13.7 to 23.0 |
| Rise in how often an edited person contradicts themselves | 5.0 | 0.9 to 9.1 |

The rise is seen, so by the locked reading the list of sentences goes back to the owner for a decision. Pilot D's large
cut moved the same 16 people by 15.8 points (10.4 to 21.2) and raised self-contradiction by 11.3.

## Two weighted sides in one person, step 1: character or copied trades?

An earlier pilot, kept on its own branch, wrote ten short money moments into a shortened life, some careful and some
chasing. Its moments told both what the person felt and whether they bought, so a buying agent could simply have
repeated the purchases in its text. Here the same moments were told two ways: **only the feeling**, stopping before the
decision, or **only the trade**, a plain scene with "I bought some" or "I bought nothing". 12 people, 10 nights, 4
mixes, 2 repeats, and the earlier text once more: 2,040 answers, all valid, $3.55. Rules in
[`locks/told.json`](locks/told.json), numbers in [`results/told.json`](results/told.json).

| Chasing moments among ten | 0 | 3 | 7 | 10 |
|---|---|---|---|---|
| Only the feeling told, share that buys | 0% | 10% | 55% | 88% |
| Only the trade told, share that buys | 0% | 13% | 67% | 99% |

- **Copied trades are not needed.** With no trade told, all-chasing people buy 88 points more often than all-careful
  ones [78, 98].
- **They are enough, though.** With no feeling told, the gap is 99 points [98, 100]. What moves an agent when both are
  told cannot be split from this.
- **Three moments of ten are not seen to move decisions** when only feelings are told: 10 points [-1, 20]. One person
  of twelve makes half of it. With only trades told it is 13 points [0, 26].

Looked at after the result ([`results/told_after.json`](results/told_after.json)), the other direction: three careful moments
in a chasing past. Over all 12 people buying drops 33 points in both tellings, but about three quarters of that comes from
lives that were careful to begin with and were rewritten as chasing. In the six lives that were chasing to begin with:

| Three careful moments, chasing lives only | Share that buys | Drop |
|---|---|---|
| Only the feeling told | 93% to 77% | 16 points [-4, 36] |
| Only the trade told | 100% to 81% | 19 points [-6, 45] |
| Both told, the earlier pilot's text | 100% to 96% | 4 points [-1, 9] |

With six people none of the three is clearly above zero, and the first two are too wide to call the effect absent.

The rule locked before the first call says stop: no second step with full-length lives, and no change to the 38 people.
Limits: ten moments in a life far shorter than the live ones, one model, one pair of types, a fresh wallet each night.

## The within-role measure, corrected

The published within-group number weighs a role by its pairs in one term and by its people in the other. If roles are not
equally noisy, that alone moves it: with identical people inside each role and an undecided largest role it shows 7.0 points
that are not there. `within_roles` uses one weight, the people of the role, for both terms. The old numbers stay beside it.

| Buy, hold or sell | Published | 95% interval | Corrected | 95% interval |
|---|---|---|---|---|
| Full life (Pilot A) | 22.6 | 16.8 to 28.3 | 24.3 | 18.9 to 29.8 |
| After the chosen edit (Pilot E) | 18.4 | 13.7 to 23.0 | 21.7 | 17.2 to 26.3 |
| No life, one text for everyone | -0.4 | -2.0 to 1.1 | -0.6 | -1.9 to 0.6 |

The conclusion stands: people of the same role differ. Here the old weights made the number too low. It does not say that
everyone differs: one cautious investor always sells and gives 4.5 of the 24.3 points; the other ten are nearly one voice (2.0).
For tomorrow's answer the corrected number is lower: 8.0 (2.1 to 13.8) with the full life, published as 11.0.

`DECISION_RULE.md` is the rule for the held-out nights. The owner approved its threshold, 10 points, on 29 Dec 2026; the
experiment itself is not approved.

## Data

The exports are frozen and are not committed. `manifest.json` holds their SHA-256; loading fails
when a file differs. They were read from the production database in a read-only transaction
(`default_transaction_read_only=on`) on 2026-12-23, plus the stored decide prompts since 23 Nov.

```bash
export EXAM_DATA=/path/to/kzai-society-exam/raw
cd research/society-exam
python -m pytest            # tests on synthetic data; record tests run when EXAM_DATA is set
python -m exam.run          # writes results/step1.json
```

Scope of step 1: Bitcoin, population `crowd-v3`, live nights 2026-11-08 to 2026-12-22 (45 nights).

## What each module answers

| Module | Question |
|---|---|
| `orders` | Did tonight's answer, the person's own stop or target, or our rule write the order? |
| `answers` | How many said up, down, flat, unsure, or nothing? |
| `hold_reasons` | Which reason does the person give for a HOLD? See `CODEBOOK.md` |
| `human` | How far is the crowd from published numbers on spot crypto investors? |
| `stops` | Was the stop shown to a person still armed? |
| `new_version` | Would version `020` show the true stop state and no leverage on the stored nights? |
| `noise` | How much do answers move when nothing changed? |
| `costs` | What would each pilot cost? |
| `prompts` | The Pilot A texts, built from the live code and person folders (needs `kzai/requirements.txt`) |
| `score` | The two numbers of Pilot A, with their intervals |
| `pilot_a` | Reads the Pilot A answers and writes `results/pilot_a.json` |
| `pilot_a_after` | What people did with their money in Pilot A |
| `settings` | Nights, people and prompt fingerprints of Pilot A |
| `prompts_b` | The Pilot B texts: the live night asked again, with one thing taken away |
| `score_b` | The numbers and the rule of Pilot B |
| `lock_b` | `python -m exam.lock_b` writes the Pilot B lock once; `check()` fails when anything changed |
| `pilot_b` | Reads the Pilot B answers and writes `results/pilot_b.json` |
| `prompts_c` | The Pilot C texts: no posts, no leader, no diary, no loss |
| `score_c` | The numbers and the rule of Pilot C |
| `lock_c` | Writes the Pilot C lock once; `check()` fails when anything changed |
| `deepseek` | Asks the second model, with a purse that stops below the owner's cap |
| `pilot_c` | Reads the Pilot C answers and writes `results/pilot_c.json` |
| `pilot_c_after` | Leader nights and archetypes in Pilot C, looked at after the result |
| `figures_abc` | Figures of the combined report |
| `habits` | Marks the ready-made trading sentences, three readings, two needed |
| `prompts_d`, `lock_d`, `pilot_d` | Texts, lock and result of Pilot D |
| `within_groups` | Do people of the same group differ from each other? Read from the Pilot A and D answers |
| `within_roles` | The same question with one weight per role, a rule for missing answers, beside the published number |
| `decision_rule` | Continue, stop or unclear on the held-out nights at the approved 10 points, and how often each comes out |
| `prompts_e`, `lock_e`, `pilot_e` | Texts, lock and result of Pilot E: only the chosen sentences go |
| `pilot_e_after` | Pilot E's edit beside Pilot D's on the same 16 people, looked at after the result |
| `prompts_told`, `score_told`, `told` | Texts, rule, lock, sending and result of the two-sided person, step 1 |
| `figures_told` | Its two figures |
| `told_after` | The other direction of step 1, split by where the life came from, looked at after the result |

`texts/edits.json` is the edit asked in Pilot E, word for word. `texts/edit_proposal.json` lists the
sentences it started from. Nothing in `kzai/` was changed.
