/**
 * The framing around the live record. Two constants are allowed here and
 * both are labelled as such wherever they render: the day the live record
 * started and the credibility floor. Every other number comes from
 * `/crowd/record`.
 */

export const TRACK_RECORD = {
  /** The first stored day of the live crowd record, from fresh wallets. */
  liveSince: '2026-09-17',
  /** Days of scored history required before anything is called a track record. */
  credibilityFloorDays: 30,
} as const

/**
 * Populations the record has run. A name is the one constant the site keeps
 * about a population, so the archive stays linkable after the API's default
 * moves on; every count, date and figure about it comes from `/crowd/record`
 * with `?population=`.
 */
export const POPULATIONS = [
  { id: 'crowd-v1', label: 'the checklist crowd', note: 'rule table, one order each, no talk', live: false },
  { id: 'crowd-v2', label: 'the persona agents', note: 'reflexes, attention, two rounds, tools, talk', live: false },
  // The one the API serves by default; a new voyage moves this flag to itself.
  { id: 'crowd-v3', label: 'the written lives', note: 'a written life each, wake-ups, follows, memory', live: true },
] as const

/**
 * The closed v1 observation window — published, not buried. History, from
 * the 2026-08-14 reality audit and the v1 post-mortem paper.
 */
export const V1_RECORD = {
  window: '2026-07-13 → 2026-08-13',
  runs: 31,
  hitRate: '23.3%',
  hitRateDetail: '7 of 30 one-day calls',
  neutralBaseline: '56.7%',
  confidenceLine: '0 of 16 calls with stated confidence above 0.2 were correct',
} as const

/**
 * How the crowd is scored, in order of weight. Money first, direction
 * second. Source: juve/README.md ("What we score") and plan 015.
 */
export const SCORING_RULES = [
  'Cohort P&L marked to real closes comes first, net of deposits: which of the six cohorts made money, against buy-and-hold over the same days. New cash is never a gain.',
  'Then the market-maker book: whether taking the other side of the crowd earned money, fees included.',
  'Then activity against the realized move: does the crowd trade harder on the days the market moves.',
  'Direction is secondary and scored by sign: a bullish or bearish call is right when the next real close moves that way, by any amount. Days the crowd says “neutral” are not calls and are not counted.',
  'Every hit count stands next to a rule that needs no crowd: always “down” on the same call days, and always “neutral” on all days under the ±1% scoring the papers use. Live and replayed days are also counted apart.',
  'The money is also set beside a passive wallet with the same start, the same deposits and the crowd’s own average share of the coin, without fees. That average is only known afterwards, so it is a hindsight comparison, not a strategy.',
  'One run per day counts — the latest per day. Reruns stay visible as extra rows; nothing is rewritten or deleted, and missed days stay missed.',
  'Below 30 scored days every surface says the sample is not credible. A rate never appears without its denominator.',
] as const

/**
 * The honesty rules the whole system runs under. Source: juve/README.md
 * ("Honesty rules"). Shown on the overview; the engineering versions live
 * on the Technology page.
 */
export const HONESTY_RULES = [
  {
    id: 'append-only',
    term: 'Append-only',
    plain:
      'Every run and every person-day is a new row. A day run twice has two rows; a published number is never rewritten.',
  },
  {
    id: 'no-backfill',
    term: 'No backfill',
    plain:
      'A paper is created only for today, and a past day replays the paper stored on that day. Gaps stay gaps.',
  },
  {
    id: 'nullable',
    term: 'Nullable, never invented',
    plain:
      'A missing input is null plus a disclosed warning. The site renders it as n/a — never as zero.',
  },
  {
    id: 'denominators',
    term: 'Denominators attached',
    plain: 'A rate never appears without its n and its spread. A percentage alone is a bug.',
  },
  {
    id: 'no-vote',
    term: 'No model votes',
    plain:
      'The verdict is arithmetic over orders. What the crowd believes is published beside it and never counted.',
  },
  {
    id: 'conserved',
    term: 'Money is conserved',
    plain:
      'Every order passes the ledger: caps come from the archetype spec, fills happen at the close, fees are charged, and no dollar appears or disappears.',
  },
] as const
