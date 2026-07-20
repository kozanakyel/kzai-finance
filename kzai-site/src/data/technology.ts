/**
 * Content for the /technology page: the three product layers and the
 * engineering rules that keep the system honest. Each rule pairs the
 * technical term (used in the page lede) with a plain-language gloss.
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
      'A five-page app to browse runs, scores and metrics',
    ],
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
