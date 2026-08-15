/**
 * Content for the /technology page: the three live layers of the
 * post-reset system, the deliverables, and the engineering rules that keep
 * it honest. Source of truth: juve/README.md and juve/docs/ARCHITECTURE.md
 * as of the 2026-08-15 reset — core = the simulation, nothing else.
 */

export type TechLayer = {
  id: string
  phase: string
  title: string
  status: 'shipped' | 'next'
  plain: string
  points: string[]
}

export const TECH_LAYERS: TechLayer[] = [
  {
    id: 'input',
    phase: 'Input',
    title: 'The daily newspaper',
    status: 'shipped',
    plain:
      'Every day the system writes itself a six-theme newspaper and derives the day’s sentiment from it. The paper is the population’s information diet — and each archetype reads only its own pages of it.',
    points: [
      'Six themed queries route 1:1 to six independent search tools',
      'One distillation call compresses the results into six nullable sections',
      'Five daily sentiment scores, derived from the digest and stored',
      'Forward-only and cache-first: a backdated search would leak hindsight',
      'Per-archetype slices — the FOMO trader literally cannot see the macro column',
    ],
  },
  {
    id: 'simulation',
    phase: 'Simulation',
    title: 'The simulation chain',
    status: 'shipped',
    plain:
      'Nine LLM calls a day, ~$0.12 per symbol. Six archetypes reason in character over their slice of the paper, and two adversarial layers interrogate what the crowd just did.',
    points: [
      'A scenario oracle: 3–5 probability-weighted futures set the stage',
      'Six personality agents with documented behavioral biases',
      'Population pressure: votes weighted by capital, not headcount — pure math, no LLM',
      'Two herding gauges — by people and by money — and their divergence',
      'Market-maker layer: where is the crowd exposed, where would liquidity get hunted',
      'Game-theory layer: who profits if price moves each way — who is walking into a trap',
      'A weighted final vote — zero LLM calls — produces bias, confidence, trap probability and an invalidation condition',
    ],
  },
  {
    id: 'scoring',
    phase: 'Scoring',
    title: 'Persistence and scoring',
    status: 'shipped',
    plain:
      'The layer that keeps the other two honest. Five tables, two shapes: inputs are per-day upserts, verdicts are append-only — a published verdict is never rewritten.',
    points: [
      'Five tables: prices, sentiments, daily_newspapers, simulation_runs, vector_databases',
      'simulation_runs is append-only — re-running a day adds a row, never rewrites one',
      'Every verdict is scored against the next real close, ±1% band, at 1-day and 7-day horizons',
      'Hit rates always print their denominator; below 30 scored days every surface says the sample is not credible',
      'Missed days stay missed — backfill would leak hindsight',
    ],
  },
]

/**
 * Positioning line for the deliverables section: daily runs feed the record,
 * the weekly review is what a reader actually sits down with.
 */
export const CADENCE_LINE =
  'Daily runs are the data backbone; the weekly review is the reading cadence.'

export type Deliverable = {
  id: string
  title: string
  /** Cadence tag shown in the card, e.g. "daily · EN / TR / DE". */
  cadence: string
  plain: string
}

export const DELIVERABLES: Deliverable[] = [
  {
    id: 'daily-pdf',
    title: 'Daily behavioral report',
    cadence: 'daily · PDF · EN / TR / DE',
    plain:
      'A trilingual PDF assembled entirely from database rows — the same rows the record is scored on, so the report can never say more than the record does. English is canonical; Turkish and German are translations of it.',
  },
  {
    id: 'weekly-pdf',
    title: 'Weekly review',
    cadence: 'weekly · PDF + narrative',
    plain:
      'A written review of each closed week: misses are named by date, pending calls stay pending, and next week’s scenarios are published together with the conditions that would invalidate them.',
  },
]

export type EngineeringRule = {
  id: string
  /** The technical term, as it appears in the page lede. */
  term: string
  /** What it means and why it matters, in plain language. */
  plain: string
  /** Highlight the rule that matters most. */
  featured?: boolean
}

export const ENGINEERING_RULES: EngineeringRule[] = [
  {
    id: 'dependency-direction',
    term: 'Enforced dependency direction',
    plain:
      'Data flows one way: ingestion → simulation → scoring. No layer can reach back and adjust the layer that feeds it — so results can never quietly influence their own inputs.',
  },
  {
    id: 'price-abstraction',
    term: 'Multi-provider price abstraction',
    plain:
      'Prices come through an interchangeable provider layer that runs key-free. If one source lies, lags or dies, the pipeline keeps running on the others.',
  },
  {
    id: 'news-triangulation',
    term: 'Six-source news triangulation',
    plain:
      'The daily paper is built from six independent search tools, so no single publication — or its editorial mood — decides what the agents believe happened.',
  },
  {
    id: 'no-llm-math',
    term: 'Math layers never call an LLM',
    plain:
      'Pressure aggregation and the final weighted vote are deterministic code. A language model may phrase the reasoning — it cannot bend the numbers. Every verdict is reproducible from its stored inputs.',
    featured: true,
  },
]
