# api — the read-only HTTP API (plan 016 stage 3)

## Purpose
FastAPI over the stored record: `/health`, `/crowd/latest`, `/crowd/days/{date}`,
`/crowd/record`, `/crowd/people`, `/crowd/messages/{date}`, `/crowd/beliefs`,
`/crowd/tool-calls/{date}`, `/newspaper/{date}`. It reads rows and computes the pure evaluator; it never calls a
model and never writes. Plan 019 stage 7 added keys only: `people[*]` gained
`round`, `follows`, `friends`, `groups`, `tools`, `reflexes`, `beliefs`,
`recent_messages`; `/crowd/days` gained `belief_line` and `messages`; the record
gained `subtype_cohorts` and `n_asleep`. A database without the stage 5–6 tables
serves empty lists, never an error (`app/queries.py::_optional`). After stage 7 the day's
`people[*]` rows gained the judgement keys (`prompt_version`, `read`, `read_note`,
`conviction`, `evidence`, `grounding_ok`, `n_tool_calls`, `standing_orders`; None or empty
for checklist, reflex and asleep rows) and `/crowd/tool-calls/{date}` lists the day's tool
calls without their stored result text (third-party snippets never leave the database). The Monza site
(plan 017) reads these endpoints instead of hand-copied constants.

## Rules
1. **Everything is `async` and loop-safe.** Handlers `await` the one process-wide
   `DataStore` on the pooled asyncpg engine (created in the lifespan). Never call
   `asyncio.run`, never open a NullPool engine per request, never block the loop
   with sync DB or HTTP calls. Production runs on one event loop per worker.
2. **Serve `app/queries.py`, do not duplicate it.** Shaping and use-cases
   (`load_*`) live there and are shared with the Streamlit pages; an endpoint is
   auth + cache + a `load_*` call + a response model. New data need = new
   `load_*` in queries first, then the endpoint.
3. **One read-only bearer key.** `KZAI_API_KEY` in settings/secrets; `/health` is
   the only open route; an unset key closes the API (503), never opens it.
4. **Cache is per process and short.** `TTLCache` + `Cache-Control: private,
   max-age=api_cache_seconds`; the data changes once a day, so minutes are plenty.
   Do not add a cache that outlives a daily run without an invalidation path.
5. **Responses are summaries of stored rows.** `/newspaper` omits the raw
   `payload`; `/crowd/days` includes journals because the page shows them. Nullable
   statistics stay `null`; every rate travels with its denominator (`CrowdTrackRecord`).
6. **Tests inject a fake store** through `create_app(store_factory=...)` and run
   free; no test may touch the real DB unless marked `db`.
7. The Docker image at the repo root serves both the API (`CMD uvicorn`) and the
   runner (override the command); `GIT_SHA` build arg is what `/health` reports.
