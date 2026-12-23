# Society exam

Does the KZAI crowd behave like 38 different people, or like one model in 38 costumes?
This folder holds the measurement and experiment code for that question. It never touches the
live crowd: it lives outside `kzai/`, no deploy workflow reads it, and it only reads frozen exports.

Persona, stop, leverage and prompt changes do **not** belong here. They are decided separately,
after the results.

| Step | What | Paid calls | State |
|---|---|---|---|
| 1 | Offline measurement on the stored record | none | done, `results/step1.json` |
| 2 | Pilot A: same wallet, with and without a life story | $2.60 | done, `results/pilot_a.json` |
| 3 | Pilot B: scorecard, optional question, true stop status | $2.67 | done, `results/pilot_b.json` |
| 4 | Pilot C: loss erased, no posts, no leader, second model | ~$2.5 Haiku, at most $2.50 DeepSeek | locked in `locks/pilot_c.json`, running |

The lower price is Anthropic's batch API, the higher one normal calls (`exam/costs.py`).
The budget cap for all steps together is $26.

## Pilot A: the stories work

10 nights, 38 people, the same wallet and the same news for everyone, with and without the life story,
each asked twice (1,520 answers).

| | Points above repeat noise | 95% interval |
|---|---|---|
| The story changes the answer for tomorrow | 9.5 | 4.1 to 14.9 |
| People differ from each other | 13.8 | 6.0 to 21.5 |

Both intervals are entirely above zero. What people did with their money differs even more
(`results/pilot_a_after.json`), but the persona cards spell out trading habits, so that part may be a
role that is followed.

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
