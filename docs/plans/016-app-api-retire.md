# Plan 016 — App rewrite, legacy retirement, read-only API

**Status:** agreed 2026-09-18; all done 2026-09-18 — stages 1-3 plus stage 4 (deploy): the API serves at `https://api.kzai.org` from a DigitalOcean droplet (Docker, Caddy TLS, GHCR image built by `deploy-api.yml`). Next: plan 017 (Monza reads the API). Three stages, done one at a time, each
its own commit on `dev` fast-forwarded to `main` and pushed (both branches are kept
identical). Nothing in the database is deleted in any stage.

**Context.** Plan 015 made the ledgered crowd the daily pipeline
(`scripts/daily_run.py`: prices → paper → sentiment → crowd + analyst note), run by
GitHub Actions (`.github/workflows/daily-crowd.yml`, 18:00 and 21:00 Istanbul, from
`main`). The Streamlit app and 2,800 lines of the six-archetype chain still read and
describe `simulation_runs`, which nothing writes any more. The live record started
2026-09-17 on population `btc-v1`.

## Stage 1 — Streamlit: three pages over stored rows, zero model calls

Replace the seven pages under `app/pages/` with three. Every page reads through
`DataStore` (`infra/db/store.py`) and the pure evaluator; no page may call a model.
Put the query/shaping functions in `app/services.py` so stage 3 can reuse them as the
API's service layer.

| Page | Content | Source |
| :--- | :--- | :--- |
| **Today** | date picker (default newest day); verdict, flows, heads, herding; market-maker book; payoff matrix with trap side; the analyst note (`payload["narrative"]`); the 36-person table (code, model, action, trigger, order $, equity, P&L %, mood) with journals expandable | `fetch_crowd_runs`, `fetch_persona_days` — mirrors `main.py crowd-day` |
| **Record** | `evaluate_crowd` output: cohort P&L table vs buy-and-hold, MM book P&L, correlations with n, verdict hit rate with denominator and spread, per-model table; two charts: crowd equity vs buy-and-hold over time, MM book equity over time | `fetch_all_crowd_runs`, `fetch_population_days`, `fetch_all_prices`, `ai/evaluation/crowd_record.py` |
| **People** | the 36 personas: code, archetype, model, traits, reading map, social visibility; each with latest wallet, mood, last journal line (from `fetch_latest_persona_states`) | `fetch_personas`, `fetch_latest_persona_states` |

Rules: every rate shows its denominator; statistics that are `None` render as `n/a`;
below 30 scored days the Record page says the sample is not credible; the `Run
Simulation` page is removed (spending happens in the pipeline, not the app).
`app/Home.py` becomes a short landing that links the three pages and shows the newest
day's verdict line. Keep `streamlit` in requirements.

## Stage 2 — Retire the six-archetype chain (one commit)

Delete, after moving the one helper the crowd chain borrows
(`_build_market_stats` in `ai/chains/financial_simulation_chain.py` → `core/crowd` or
`core/analytics`):

- `ai/chains/financial_simulation_chain.py`, `ai/chains/crypto_analysis_chain.py`,
  `ai/chains/daily_report_chain.py`, `ai/chains/customer_report_chain.py`,
  `ai/chains/weekly_report_chain.py`
- `ai/agents/simulation/` except `persona_agent.py`; `ai/agents/report_agent.py`,
  `ai/agents/reporting/`
- `ai/prompts/simulation/{personality_prompts,market_maker_prompt,game_theory_prompt,scenario_prompt,population_summary}.py`,
  `ai/prompts/reporting/`, `ai/prompts/crypto/report_writer_prompt.py`
- `ai/services/simulation/` except `persona_decision_service.py` and
  `crowd_analyst_service.py`; `ai/services/reporting/`
- `ai/schemas/simulation/{game_theory,market_maker,population,scenario,simulation_result,simulation_context}.py`
  (keep `personality.py` for the archetype enum and profiles, `crowd_narrative.py`)
- `infra/reporting/` (PDF/MD renderers), the old app pages, the `analysis`,
  `report`, `simulation`, `weekly-report`, `customer-report` commands in `main.py`
  and their configs in `ai/config/ai_settings.py`
- the tests that cover the above (`tests/unit_tests/simulation/`, reporting tests,
  `tests/integration_tests/simulation/`, the old chain integration test)

Keep: `simulation_runs` table and its ORM/repository/record, `ai/evaluation/track_record.py`
and the `evaluate` command (the 21 historical rows stay scoreable), `core/analytics`,
the newspaper and sentiment agents, `metrics`. Update `AGENTS.md` files, README
section 10 and ARCHITECTURE's legacy section to say the code is gone and where the
record lives. The free test suite must stay green (expect ~250 tests after removal).

## Stage 3 — Read-only FastAPI

`api/` package, `fastapi` + `uvicorn` in requirements, one read-only bearer key
(`KZAI_API_KEY` in settings and GitHub secrets), `Cache-Control` of a few minutes,
CORS for the Monza domain. Endpoints, all served from `app/services.py` functions:

| Endpoint | Returns |
| :--- | :--- |
| `GET /crowd/latest` | newest crowd_run with narrative |
| `GET /crowd/days/{date}` | one run + its 36 persona_days |
| `GET /crowd/record` | `CrowdTrackRecord` |
| `GET /crowd/people` | personas + latest wallets |
| `GET /newspaper/{date}` | digest (sections), sources_ok |
| `GET /health` | db reachable, newest day, schema head |

Add a `Dockerfile` (python 3.11-slim, requirements, `uvicorn api.main:app`) usable by
both the API and the runner; deploy target Fly.io or Railway (owner's choice). Then
the Monza rewrite ("Watch the crowd.") reads these endpoints instead of hand-copied
constants — that is plan 017.

*For informational purposes only. Not financial advice.*
