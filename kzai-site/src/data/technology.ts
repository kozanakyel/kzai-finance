/**
 * Content for the /technology page: the three layers of the crowd system,
 * the engineering rules that keep it honest, and the read-only API. Source
 * of truth: juve/README.md and docs/ARCHITECTURE.md as of plan 015/016
 * (2026-09-17/18) — the crowd, nothing else.
 */

export type TechLayer = {
  id: string
  phase: string
  title: string
  plain: string
  points: string[]
}

export const TECH_LAYERS: TechLayer[] = [
  {
    id: 'inputs',
    phase: 'Inputs',
    title: 'Prices, the paper, sentiment',
    plain:
      'Every day the system fetches a 45-day price window, writes itself a six-theme newspaper and derives five sentiment scores from it. The paper is the crowd’s information diet — and each person reads only their own pages of it.',
    points: [
      'Prices through a key-free provider chain: yfinance, then Binance, then ccxt',
      'One query-generation call, six searches routed by theme, one distillation into six nullable sections',
      'Five sentiment scores over the digest — overall, bitcoin, trader, fed, politics',
      'Forward-only and cache-first: a paper exists only for the day it was written',
      'Reading maps per person: full section, headline only, or nothing — plus a whale alert and, for social readers, retail chatter as counts',
    ],
  },
  {
    id: 'crowd',
    phase: 'The crowd',
    title: '36 people, one order each, a ledger',
    plain:
      'Thirty-six named people minted from six archetypes, each with a wallet carried forward, a loss tolerance, a patience, a leverage and a model. A language model answers one question per person: which of your rules fires, and how much do you move? Arithmetic does the rest.',
    points: [
      'Mark to market before anyone reads: P&L, drawdown, streak, regret and mood are computed',
      'A fixed seven-block input per person — me, market, sentiment, my pages, social, wallet, my journal — hashed and stored',
      'Ordered triggers with caps in every archetype prompt; HOLD is the default and the trigger must be named',
      'The ledger fills capped orders at the close with a fee; money is conserved on every path',
      'A computed market-maker book takes the other side and is marked daily',
      'A computed payoff matrix: what the crowd’s own rules would force at ±3% and ±5%',
      'Verdict by arithmetic — neutral unless net flow clears a margin of equity — then one analyst call that explains and never votes',
    ],
  },
  {
    id: 'surfaces',
    phase: 'Surfaces',
    title: 'Append-only tables, a read-only API, this site',
    plain:
      'Two append-only tables hold every run and every person-day. A read-only API serves them, this site reads it through a proxy, and a daily email carries the same note. Nothing on any surface can say more than the rows do.',
    points: [
      'crowd_runs and persona_days: append-only, UUID keys, a day run twice has two rows',
      'The evaluator joins stored rows against real closes at $0 — cohort P&L, book P&L, activity, verdict with n',
      'Six GET endpoints, bearer-keyed, cached five minutes; every stat nullable',
      'This site reads those endpoints and nothing else — it never calls a model and never writes',
      'One result email per daily run, assembled from the same rows',
    ],
  },
]

export type EngineeringRule = {
  id: string
  term: string
  plain: string
  featured?: boolean
}

export const ENGINEERING_RULES: EngineeringRule[] = [
  {
    id: 'dependency-direction',
    term: 'Enforced dependency direction',
    plain:
      'Data flows one way: inputs → crowd → scoring. No layer can reach back and adjust the layer that feeds it — so results can never quietly influence their own inputs.',
  },
  {
    id: 'price-abstraction',
    term: 'Multi-provider price abstraction',
    plain:
      'Prices come through an interchangeable provider chain that runs key-free. If one source lies, lags or dies, the pipeline keeps running on the others.',
  },
  {
    id: 'news-triangulation',
    term: 'Six-source news triangulation',
    plain:
      'The daily paper is built from independent search tools, one per theme with a fallback route, so no single publication — or its editorial mood — decides what the crowd believes happened.',
  },
  {
    id: 'no-vote',
    term: 'No language model votes on the verdict',
    plain:
      'The verdict is net flow against a margin, computed from filled orders. The analyst note is written afterwards from those numbers and may not contain a figure that is not in its input.',
    featured: true,
  },
  {
    id: 'ledger',
    term: 'Every order passes the ledger',
    plain:
      'A model returns an order, not a trade. The ledger caps it by the archetype spec, fills it at the close, charges the fee and marks the wallet. Money is conserved; a stored day replays at $0.',
    featured: true,
  },
  {
    id: 'no-llm-math',
    term: 'Math layers never call a model',
    plain:
      'Mark-to-market, the ledger, aggregation, the market-maker book, the payoff matrix and the verdict are deterministic code. The same stored inputs always give the same numbers.',
  },
]

export type ApiEndpoint = {
  path: string
  returns: string
  feeds: string
}

/** The six endpoints this site reads, through the same-origin proxy. */
export const API_ENDPOINTS: ApiEndpoint[] = [
  {
    path: 'GET /health',
    returns: 'status, newest day, days stored, schema state, version',
    feeds: 'the footer status line',
  },
  {
    path: 'GET /crowd/latest',
    returns: 'the newest run and a one-line verdict',
    feeds: 'the overview hero',
  },
  {
    path: 'GET /crowd/days/{date}',
    returns: 'a full day: run, market, sentiment, note, payoff matrix, 36 person rows',
    feeds: 'the Today page',
  },
  {
    path: 'GET /crowd/record',
    returns: 'the scored record, credibility flag, equity series',
    feeds: 'the Record page',
  },
  {
    path: 'GET /crowd/people',
    returns: 'the 36 people: traits, reading maps, latest wallets',
    feeds: 'the People page',
  },
  {
    path: 'GET /newspaper/{date}',
    returns: 'the six-section digest and how many sources answered',
    feeds: 'Today · what they read',
  },
]
