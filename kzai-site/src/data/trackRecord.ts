/**
 * Single source of truth for the public track-record numbers, so they
 * cannot drift between sections. Update these by hand as the run log grows.
 */

export const TRACK_RECORD = {
  runs: 8,
  scoreableDays: 6,
  /** Directional hit rate over scoreable days, 0–1. */
  hitRate: 0.5,
  /** Days of history required before anything is called a track record. */
  credibilityFloorDays: 30,
  asOf: 'July 2026',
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
  'Calibration is reported: when we say 70% confidence, we track whether we are right about 70% of the time.',
  'No accuracy number is published without its baselines, denominator and exclusions.',
] as const
