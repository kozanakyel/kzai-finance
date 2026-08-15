/**
 * Single source of truth for the public track-record framing, so it cannot
 * drift between sections. The stored record restarted 2026-08-15 under the
 * clean post-reset schema (see RESTART_NOTE); per juve's non-negotiable
 * rule, no hit rate or run count appears anywhere without its baselines,
 * denominator and exclusions — so until the new clock has verified days
 * behind it, the site shows the restart date and the closed v1 window's
 * published result, not a live number.
 */

export const TRACK_RECORD = {
  /** The day the stored record restarted under the clean schema. */
  clockRestartedOn: '2026-08-15',
  /** Days of history required before anything is called a track record. */
  credibilityFloorDays: 30,
  asOf: 'August 2026',
} as const

/**
 * The closed v1 observation window — published, not buried. These numbers
 * are the site's proof that the scoring machinery means what it says.
 * Source: the 2026-08-14 reality audit and the v1 post-mortem paper.
 */
export const V1_RECORD = {
  window: '2026-07-13 → 2026-08-13',
  runs: 31,
  hitRate: '23.3%',
  hitRateDetail: '7 of 30 one-day calls',
  neutralBaseline: '56.7%',
  confidenceLine:
    '0 of 16 calls with stated confidence above 0.2 were correct',
} as const

/**
 * The honest story behind the resets. This callout is the product: a track
 * record you can trust is one whose exclusions are named out loud.
 */
export const RESTART_NOTE = {
  title: 'Why the clock restarted — twice',
  paragraphs: [
    'The smaller reset came first. In late July we found that a smoke-test calibration — parameters explicitly labeled fake — had steered the numeric engine’s forecasts for a week. Those days were excluded, the selection bug was fixed, and the clocks were reset to August 1.',
    'The larger reset is the one that matters. On 2026-08-14 every stored verdict was audited against realized closes, and the result was unambiguous: 23.3% directional accuracy against 56.7% for an always-NEUTRAL baseline, no significant signal in any behavioral aggregate, and an anti-calibrated confidence score. On 2026-08-15 the project was cut back to the simulation core, the failed components were removed, the full negative result was published as a paper, and the stored record restarted from zero under the clean schema.',
    'Finding the failure, publishing it with its denominators, and restarting in public is not damage control. It is the scoring machinery working exactly as designed — and it is the only reason the failure took 25 days to surface instead of years.',
  ],
} as const

/**
 * How the restarted record is scored. Deliberately minimal: one question
 * per day, one lazy baseline that the v1 window proved is the real bar.
 */
export const SCORING_RULES = [
  'One question per day: the simulation said X, the market then did Y — scored at the next real close, ±1% band, horizons pinned (short-term = 1 day, medium-term = 7).',
  'One run per day, logged append-only. Re-running a day adds a visible row; nothing is rewritten or deleted. Missed days stay missed — backfilling would leak hindsight.',
  'Always-NEUTRAL prints beside every number. The v1 window taught us it is the number to beat — it scored 56.7% while the simulation scored 23.3%.',
  'Confidence calibration is scored, not assumed: when the system says 0.7, we publish whether 0.7-confidence calls are actually right more often.',
  'No hit rate appears without its denominator and its exclusions, and below 30 scored days every surface says the sample is not credible.',
] as const
