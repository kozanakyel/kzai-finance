# Keeping what the model really received

Shortcut #71. Every close-of-day decision of the live crowd is kept word for word, so an experiment can later be
checked or repeated on exactly what the model saw. Code: `app/infra/llm/recorder.py` (records),
`app/infra/model_inputs/` (stores), `app/crowd/chain.py` (hands the day over).

## The gap

`persona_days.input_hash` proves that a user message is the one that was sent. It cannot give the message
back, and it does not cover the system prompt, the settings, the tool turns or a correction turn.
Langfuse shows the user message for 30 days on our plan and never receives the system prompt.

## What is recorded

A hook on the HTTP client keeps the **request body as it leaves the machine**, below PydanticAI and the
provider SDKs. Nothing is rebuilt from code afterwards. One row per request, in order:

| | Field |
|---|---|
| Whose | `run_id`, `experiment_id` + `arm` (empty for the live crowd), person, coin, day, task, `prompt_version`, git commit |
| Sent | the whole body: system prompt, messages, tool definitions; `settings` = every other key in it (max_tokens, effort, caching) |
| Which step | `first`, `tool_turn`, `repair`, `retry` (the SDK sent it again), `backup` (DeepSeek) |
| Came back | HTTP status, the model that answered, the provider's request id, the whole answer (not for a streamed answer; the decide call does not stream) |
| Proof | SHA-256 of the body, the system prompt, the first user message and the answer |

`input_hash` is copied next to the hash of the recorded user message, so old and new records join on it.
No existing hash, seal or row is changed.

Bodies are cut where text repeats (layers of the system prompt, newspaper pages) and each piece is stored
once under its hash. The cuts are positions in the raw bytes, so joining the pieces always gives the body back;
reading checks it against its hash.

## Where: three options

Measured by replaying the 211 real decisions of 23 and 24 December 2026 against a local stand-in for the provider:
about 8 MB a night leaves the machine; zipped one by one that is 2.9 MB, with repeated pieces stored once
**1.8 MB**, so about **0.7 GB a year** for the three coins. Saving a night takes 0.7 seconds.

| | Own database in our Postgres (chosen) | R2 files + pointer | Langfuse |
|---|---|---|---|
| Who can read | the database owner only | whoever holds the bucket key | everyone in the Langfuse project, and Langfuse |
| Kept for | as long as we want | as long as we want | 30 days free, 90 days $29/month, 3 years $199/month |
| Extra cost | $0 (89 GB free on the disk) | $0 (10 GB free, then $0.0185 per GB-month) | see above |
| Weak side | grows the nightly backup | second system and key; a pointer can lose its file | the exact bytes and settings still need our own hook |

Prices read on 28 December 2026: [Langfuse](https://langfuse.com/pricing), [R2](https://developers.cloudflare.com/r2/pricing/).

The backup job keeps about eight nightly dumps, so after a year these inputs would use about 5 to 6 GB of R2.

## Who can read it

- **Can:** whoever is root on the server or holds the database owner's password, and whoever can read the
  private backup bucket. That includes the deploy key and any agent given SSH access.
- **Cannot:** the public API, the site, the MCP server, any other database role, `refresh_local_db.sh` (it
  copies `kzai` only), Langfuse, this public repository.
- A new table inside `kzai` would not do: the API's role may read every new table there. `python main.py inputs-db`
  lists any role besides the owner that could open the database, and fails if there is one.

## What must never be in it

- **Keys, tokens, passwords.** Headers are not read, and that is where keys travel. Each body is also searched
  for every secret the process holds and for common key shapes. On a match no text is kept, only the hash
  and the reason.
- **Text of real private people.** The 38 are invented and no visitor text enters a decision.
- **It does hold other people's writing:** newspaper pages and web search results are part of the input.
  They are already stored in `kzai`. This copy is for checking and repeating experiments, never for publishing.

## How long

No automatic deletion: an experiment may be repeated years later and the size is small.
`delete_content` (in `store.py`) removes the text of chosen calls; the row, its hashes and the reason stay. The deleted text
leaves the backups after about eight days.

## When storing fails

Requests are held in memory and written once, after the last model call, in one transaction with a time limit.
A failure becomes a warning on the run and the day goes on; a broken recorder does not stop a call either.
Run warnings are public, so they only say how many decisions have no kept input; the reason is in the server log.
What is lost then: those inputs. If the process dies before the write they are lost too, as the
decisions themselves are.

## What the fixed example shows

`tests/unit_tests/model_inputs/` runs the real decide agent on one invented day against a local server that writes down the bytes it
receives. The store must return exactly those bytes.

| Checked | |
|---|---|
| Overload and retry, tool turn, wrong answer and correction, backup model | bytes identical |
| System prompt, max_tokens, effort, tool definitions | in the record |
| `input_hash` = SHA-256 of the recorded first user message | yes |
| 38 calls at once | none mixed |
| Database down, database silent, recorder broken, no answer from the provider | the decision or the usual flagged HOLD stands |
| A key inside a text | text withheld |
| A changed or missing piece | reading refuses |

The correction turn exists in `PersonaAgent`, but nothing triggers it in the live crowd since answers stopped
being checked. The example uses a service that does check.

The replay of the 211 real decisions also came back identical, and every `input_hash` matched. Its system
prompts were rebuilt for their size, so it says nothing about what those nights' system prompts were.

The tests need a local Postgres (`initdb`), which they start in a temporary folder, and are skipped without one.

## Turning it on

The code records only when `KZAI_INPUTS_DATABASE_URL` is set (`deploy/docker-compose.yml`, `kzai-jobs` only) and
the database exists. Until then a run goes on as before. The nightly backup skips the database until it exists.
Once, on the server, after the release:

    cd /srv/kzai && docker compose exec kzai-jobs python main.py inputs-db --create

It makes a second database in the running `kzai-pg`, closes it to every role but its owner and applies
`schema.sql`. No restart; the next close is the first one kept. The morning after:

    docker compose exec kzai-jobs python main.py inputs-show --date <day>

counts the decisions of the stored runs and checks each kept input against its hashes.

To stop: remove the address from the compose file. To restore after losing the server: run `inputs-db --create` first,
then restore the dump into it, so that the copy is closed too.

## Experiments

Offline experiments use the same two calls: `recording(Call(..., experiment_id="...", arm="..."))` around the
request and `save(address, calls)` at the end. Wake-ups, talk and Sunday notes go through the same HTTP client and
are not recorded; they would need only a `recording` block.
