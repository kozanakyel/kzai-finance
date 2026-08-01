/**
 * Single source of truth for the public track-record framing, so it cannot
 * drift between sections. The clock restarted 2026-08-01 (see RESTART_NOTE);
 * per juve's non-negotiable rule, no hit rate or run count appears anywhere
 * without its baselines, denominator and exclusions — so until the new clock
 * has verified days behind it, the site shows the restart date, not a number.
 */

export const TRACK_RECORD = {
  /** The day both engine track-record clocks restarted. */
  clockRestartedOn: '2026-08-01',
  /** Days of history required before anything is called a track record. */
  credibilityFloorDays: 30,
  asOf: 'August 2026',
} as const

export type EngineVersion = {
  id: string
  /** The engine version tag, exactly as it appears in the run log. */
  tag: string
  plain: string
}

/** The engine versions the restarted record is segmented by. */
export const ENGINE_VERSIONS: EngineVersion[] = [
  {
    id: 'llm-chain',
    tag: 'phase3c-newspaper',
    plain: 'the LLM simulation chain — six agents, market maker, game theory',
  },
  {
    id: 'numeric',
    tag: 'engine-numeric-v2',
    plain: 'the numeric population engine — 64 seeded replications a day',
  },
]

/**
 * The honest story behind the reset. This callout is the product: a track
 * record you can trust is one whose exclusions are named out loud.
 */
export const RESTART_NOTE = {
  title: 'Why the clock restarted',
  paragraphs: [
    'In late July we found that a smoke-test calibration — parameters explicitly labeled fake, run only to test the plumbing — was being picked up as if it were a real calibration, and had steered the numeric engine’s daily forecasts from July 25 to July 31.',
    'Those days were excluded, the selection bug was fixed so fake-labeled runs can never be chosen again, and both track-record clocks were reset to August 1, 2026. The earlier July sample — 8 runs, 6 scoreable days, ~50% directional hits against the same honest baselines — is retired with them: it was a plumbing check under older engine versions, and it stays labeled as one.',
    'Finding the contamination, excluding it, and saying so in public is not damage control. It is the scoring machinery working exactly as designed.',
  ],
} as const

export type Baseline = {
  id: string
  label: string
  plain: string
}

/**
 * The honest baselines every simulation call is scored against — on the
 * identical day set, one run per day.
 */
export const BASELINES: Baseline[] = [
  {
    id: 'xgboost',
    label: 'XGBoost',
    plain:
      'Our own machine-learning model. If the simulation cannot beat our own simpler model, we say so.',
  },
  {
    id: 'always-up',
    label: 'Always-UP',
    plain:
      'A strategy that just says "up" every single day. In a bull market it looks brilliant — which is exactly why it must be shown.',
  },
  {
    id: 'persistence',
    label: 'Persistence',
    plain:
      'Assumes tomorrow repeats today. The classic naive forecast that many paid services quietly fail to beat.',
  },
]

export const SCORING_RULES = [
  'Every model is scored on the identical set of days — no cherry-picking.',
  'One run per day, logged to an append-only record. Nothing is re-run or deleted.',
  'Every verdict names its horizon: a short-term call is scored at 1 day, a medium-term call at 7.',
  'Calibration is reported: when we say 70% confidence, we track whether we are right about 70% of the time.',
  'No accuracy number is published without its baselines, denominator and exclusions.',
] as const
