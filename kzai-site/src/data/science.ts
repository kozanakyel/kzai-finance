/**
 * Content for the /science page: the v1 post-mortem. Source of truth:
 * juve/docs/paper/main.typ, juve/docs/notes/2026-08-14-reality-audit.md
 * (methodology + raw numbers) and juve/README.md.
 *
 * The rule this page lives by: every number keeps its denominator, and the
 * baselines print next to the result they embarrass.
 */

export type HitRateRow = {
  predictor: string
  /** Hit rate at the one-day horizon, with denominator where it exists. */
  atOneDay: string
  note: string
  /** Highlight the simulation's own row. */
  isSimulation?: boolean
}

/**
 * Directional accuracy over the 31-run window, short-term bias at one day
 * (n=30 scoreable), all prompt versions pooled — audit §1.
 */
export const HIT_RATES: HitRateRow[] = [
  {
    predictor: 'The simulation',
    atOneDay: '23.3% (7/30)',
    note: 'Nine LLM calls a day, six archetypes, two adversarial layers.',
    isSimulation: true,
  },
  {
    predictor: 'Always-NEUTRAL',
    atOneDay: '56.7%',
    note: 'Say "nothing happens" every day. The laziest possible strategy — and the number to beat in a flat month.',
  },
  {
    predictor: 'XGBoost',
    atOneDay: '36.7%',
    note: 'The throwaway baseline model — and the best-performing model in the whole system.',
  },
  {
    predictor: 'Persistence',
    atOneDay: '33.3%',
    note: 'Assume tomorrow repeats today.',
  },
  {
    predictor: 'Always-UP',
    atOneDay: '20.0%',
    note: 'Say "up" every day.',
  },
]

export type Finding = {
  id: string
  /** The number, rendered large. */
  stat: string
  label: string
  plain: string
}

/** The audit findings beyond the headline hit rate. */
export const FINDINGS: Finding[] = [
  {
    id: 'correlations',
    stat: '0 / 21',
    label: 'signal correlations significant',
    plain:
      'Every stored behavioral aggregate — capital flow, buy pressure, both herding gauges, confidence — was tested against forward returns at three horizons. Nothing was significant, and the best p-value (0.092) is almost exactly what pure noise produces across 21 tests. Capital flow and herding even carried the wrong sign.',
  },
  {
    id: 'confidence',
    stat: '0 / 16',
    label: 'confident calls correct',
    plain:
      'Confidence was anti-calibrated: every single call with stated confidence above 0.2 was wrong. Low-confidence calls were right half the time — because they co-occurred with NEUTRAL, and neutrality was common. Confidence rose exactly when the system committed to a direction, which is exactly where it failed.',
  },
  {
    id: 'frozen',
    stat: '31 / 31',
    label: 'runs where the Methodical Investor chose HOLD',
    plain:
      'Two of six minds were constants. The Methodical Investor never once deviated from HOLD; the Whale — 35% of all price impact — moved once. A population whose largest member never acts cannot transmit information: every pressure aggregate ever stored was missing its biggest source of variance.',
  },
  {
    id: 'overcalling',
    stat: '16',
    label: 'directional calls in a 59%-neutral month',
    plain:
      'The market moved beyond ±1% on only 13 of 32 days, yet the system issued 16 directional calls — distributed almost independently of what happened. It manufactured signal from a flat tape.',
  },
]

export type Cause = {
  id: string
  title: string
  plain: string
}

/** The structural diagnosis, in order of weight — paper §6. */
export const CAUSES: Cause[] = [
  {
    id: 'always-an-opinion',
    title: 'LLM agents always have an opinion',
    plain:
      'Ask six language-model personalities what they think and they will answer, every day, flat tape or not. Aggregation then converts those opinions into a directional verdict. The weighted vote had no structural "no signal" branch — and most days of a real market are no signal. More data does not fix this; a redesign might.',
  },
  {
    id: 'frozen-heavies',
    title: 'The heavy agents were frozen',
    plain:
      'The two archetypes carrying roughly 65% of the capital weight between them barely acted, for the entire history of the project. A five-line query on day three would have caught it; instead it ran for a month inside a nine-call chain. This is an architecture bug, not sampling noise.',
  },
  {
    id: 'bolt-ons',
    title: 'The bolt-ons carried nothing',
    plain:
      'XGBoost, the numeric population engine and the genetic-algorithm calibration each failed on their own terms — a constant forecast, a NOT-MET calibration, a baseline that outscored the product. They were removed rather than tuned.',
  },
]

export type RemovedComponent = {
  id: string
  name: string
  verdict: string
}

/**
 * What the 2026-08-15 reset removed. These were live components, deleted
 * after a measured audit — not unfinished ideas quietly dropped.
 */
export const REMOVED: RemovedComponent[] = [
  {
    id: 'xgboost',
    name: 'XGBoost prediction model',
    verdict:
      '36.7% at one day — the best model in the system, and still worse than doing nothing. Removed with its echo in every record.',
  },
  {
    id: 'numeric-engine',
    name: 'Numeric population engine',
    verdict:
      'Its daily forecast was a constant: NEUTRAL on all 18 short-term days (exactly the always-NEUTRAL baseline), the opposite constant at 7 days (0/12). A constant presented as a second opinion is worse than no second opinion.',
  },
  {
    id: 'ga',
    name: 'Genetic-algorithm calibration',
    verdict:
      'One real run, honestly reported NOT MET, never repeated. Its one durable insight — the parameters are not identifiable from stylized facts alone — was extracted; further runs would have produced parameter sets nobody ships.',
  },
  {
    id: 'versioning',
    name: 'Engine versioning',
    verdict:
      'With one engine left there is nothing to segment. The clean restarted record replaces the version tags.',
  },
  {
    id: 'news-feed',
    name: 'Standalone news feed',
    verdict:
      'Superseded by the six-theme daily newspaper — one input layer instead of two paid ones.',
  },
]

/**
 * The component that unambiguously worked: the measurement apparatus.
 * It is the argument for publishing a negative result at all.
 */
export const APPARATUS = {
  lede: 'The failure was visible in 25 days instead of after years of narrative, because the scoreboard was built before there was anything worth scoring.',
  points: [
    'Append-only persistence: every verdict was stored before its outcome existed. Re-running a day adds a visible row; it can never overwrite one.',
    'No backfill: the pipeline refuses to research a past date, because a search run today about last Tuesday returns articles written after last Tuesday. Gaps stay gaps.',
    'Nullable, never invented: a missing input becomes a disclosed warning on the run record — not a fabricated neutral.',
    'Denominators always printed: no hit rate appears anywhere without its n, its baselines and its exclusions.',
  ],
  closing:
    'The audit that killed the product was a straight join of stored verdicts against realized closes — an afternoon of work on the project’s own data, with no possibility of hindsight. Most systems in this category structurally cannot be audited that way. That, not any model output, is the asset.',
} as const
