/**
 * Content for the /technology page: the four product layers, the customer
 * deliverables, and the engineering rules that keep the system honest.
 * Each rule pairs the technical term (used in the page lede) with a
 * plain-language gloss.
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
    id: 'report',
    phase: 'Phase 1',
    title: 'Research pipeline',
    status: 'shipped',
    plain:
      'Turns raw market data into a cited, readable daily report — the kind of research desk output that usually sits behind an institutional paywall.',
    points: [
      'Price history through a multi-provider abstraction',
      'News triangulated across six independent sources',
      'Social sentiment scoring',
      'An XGBoost model as the statistical anchor',
      'Compiled to Markdown and PDF with every claim cited',
    ],
  },
  {
    id: 'simulation',
    phase: 'Phase 2',
    title: 'Behavioral simulation',
    status: 'shipped',
    plain:
      'Simulates the people in the market instead of curve-fitting the price. Six archetypes reason about the same day, and their capital-weighted decisions become measurable pressure.',
    points: [
      'A scenario oracle: 3–5 probability-weighted futures set the stage',
      'Six personality agents with documented behavioral biases',
      'Population pressure: votes weighted by capital, not headcount',
      'Two herding gauges — by people and by money',
      'Market-maker layer: liquidity hunt zones and the crowded side',
      'Game-theory layer: trap type, trap probability, and who profits',
      'Output: bias, confidence, trap probability, invalidation condition',
    ],
  },
  {
    id: 'validation',
    phase: 'Phase 3A',
    title: 'Validation layer',
    status: 'shipped',
    plain:
      'The layer that keeps everything above it honest. Every daily run is logged, scored against baselines, and checked against the statistical signatures of real markets.',
    points: [
      'Stylized-facts metrics: fat tails, volatility clustering',
      'Append-only run log — results cannot be quietly rewritten',
      'Track-record evaluator vs. honest baselines on identical days',
      'Calibration tracking: does 70% confidence mean 70% right?',
      'A nine-page app to browse runs, scores, calibrations and reports',
    ],
  },
  {
    id: 'engine',
    phase: 'M2 · M3',
    title: 'Numeric population engine',
    status: 'shipped',
    plain:
      'Scales the six archetypes into a full simulated population. Pure numpy, zero LLM calls inside the engine, fully seeded — the same inputs always produce the same market.',
    points: [
      'One bounded LLM call a day maps the news into parameter tilts — it can nudge the dials, never touch the math',
      'Parameters found by genetic-algorithm search, validated walk-forward on data they never trained on',
      'A daily $0 verdict: 64 seeded replications, published as an agreement fraction — never a single lucky run',
    ],
  },
]

/**
 * Positioning line for the deliverables section: daily runs feed the record,
 * the weekly review is what a customer actually sits down with.
 */
export const CADENCE_LINE =
  'Daily runs are the data backbone; the weekly review is the customer cadence.'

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
      'A trilingual PDF assembled entirely from database rows — the market-maker and game-theory tables are the centerpiece, and the track record ships inside it with its baselines, denominator and exclusions. English is canonical; Turkish and German are translations of it.',
  },
  {
    id: 'weekly-pdf',
    title: 'Weekly expert review',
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
      'Data flows one way: ingestion → simulation → validation. No layer can reach back and adjust the layer that feeds it — so results can never quietly influence their own inputs.',
  },
  {
    id: 'price-abstraction',
    term: 'Multi-provider price abstraction',
    plain:
      'Prices come through an interchangeable provider layer. If one exchange API lies, lags or dies, the pipeline keeps running on the others.',
  },
  {
    id: 'news-triangulation',
    term: 'Six-source news triangulation',
    plain:
      'The news read is built from six independent outlets, so no single publication — or its editorial mood — decides what the agents believe happened.',
  },
  {
    id: 'no-llm-math',
    term: 'Math layers never call an LLM',
    plain:
      'Pressure, herding and trap math are deterministic code. A language model may phrase the report — it cannot bend the numbers. Same inputs, same result, every time.',
    featured: true,
  },
]
