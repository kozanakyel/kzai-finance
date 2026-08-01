/**
 * Content for the /science page: the M2 numeric population engine and the
 * M3 genetic-algorithm calibrator. Source of truth: juve/docs/ROADMAP.md,
 * juve plans 006 and 009 (engine + GA implementation), and
 * juve/docs/plans/001-stylized-facts-foundation.md (real-BTC reference
 * values and default fitness weights).
 *
 * Both milestones are shipped: the M2 realism criterion was met 2026-07-24
 * (verified on four seed bases) and the M3 calibration passed its
 * walk-forward gate 2026-07-25. Status fields are part of the content on
 * purpose — keep them in lockstep with the juve run log.
 */

export type EngineFact = {
  id: string
  term: string
  plain: string
  /** Optional inline formula, rendered in mono. */
  formula?: string
}

export const ENGINE = {
  status: 'shipped' as const,
  statusLabel: 'M2 · criterion met, 2026-07-24',
  /** Per-personality Markov states, in transition order. */
  markovStates: [
    'watching',
    'accumulating',
    'fomo',
    'holding',
    'exiting',
    'panic_sell',
  ],
  facts: [
    {
      id: 'markov',
      term: 'One state machine per personality',
      plain:
        'Every simulated participant walks a Markov chain — watching, accumulating, fomo, holding, exiting, panic-selling — with transition odds set by its archetype. The FOMO trader and the Whale see the same market and move through it very differently.',
    },
    {
      id: 'pareto',
      term: 'Capital follows a power law',
      plain:
        'Wealth is drawn from a Pareto distribution (α ≈ 1.5): a handful of participants hold most of the money, exactly as on-chain holder data shows. Price impact concentrates where the capital is.',
    },
    {
      id: 'price-update',
      term: 'Excess demand moves price',
      plain:
        'Each step, buyers minus sellers sets the price update — with asymmetric impact coefficients, because real markets fall harder than they rise — plus noise to keep it honest.',
      formula: 'p(t+1) = p(t) · (1 + a(D − S)) + δ',
    },
    {
      id: 'herding',
      term: 'Imitation-threshold herding',
      plain:
        'Participants copy their neighbors once enough of them move — the mechanism behind cascades and capitulation. This is the single most important lever for making the simulated market look real.',
    },
    {
      id: 'llm-role',
      term: 'The LLM sets the stage, never the steps',
      plain:
        'One cheap language-model call maps the day’s news and sentiment into engine parameters. After that the engine runs in pure numerics — millions of steps, zero LLM calls, milliseconds per run.',
    },
  ] as EngineFact[],
  exitCriterion:
    'Success is a statistic, not a screenshot: the engine must reproduce fat tails (excess kurtosis > 0) and volatility clustering (positive abs-return autocorrelation at lags 1–20) — the documented signatures of real markets. Met 2026-07-24, verified on four independent seed bases.',
}

export const GA = {
  status: 'shipped' as const,
  statusLabel: 'M3 · calibrated, walk-forward validated',
  params: {
    genes: '~15 bounded parameters',
    populationSize: 50,
    tournamentK: 2,
    crossover: 0.7,
    mutation: 0.05,
    elitism: 2,
    replications: 10,
  },
  geneExamples:
    'population and capital shares, Markov transition perturbations, impact coefficients, herding threshold, memory windows, noise',
  fitnessGloss:
    'Fitness is the normalized distance between the simulated market’s statistical fingerprint and real BTC’s — smaller is more realistic. Every candidate is scored on the same fixed random seeds, so luck cannot masquerade as fitness.',
  walkForwardGloss:
    'The winning parameter set is re-tested on the most recent 150 daily closes — data it has never seen, with fresh seeds. If it only wins on the data it trained on, it is rejected. This gate is implemented and passing, not planned; the calibrated parameters are persisted as an explicit artifact.',
}

export type StylizedTarget = {
  metric: string
  real: string
  weight: string
  plain: string
}

/**
 * The fitness targets: real-BTC reference values (365-day window) and the
 * default fitness weights, from juve/docs/plans/001.
 */
export const STYLIZED_TARGETS: StylizedTarget[] = [
  {
    metric: 'Excess kurtosis',
    real: '≈ 6.9',
    weight: '0.30',
    plain:
      'Fat tails — extreme days happen far more often than a bell curve allows.',
  },
  {
    metric: 'ACF |returns|, lag 1',
    real: '≈ 0.20',
    weight: '0.20',
    plain: 'Volatility clustering — wild days follow wild days.',
  },
  {
    metric: 'Std of daily returns',
    real: '≈ 0.022',
    weight: '0.20',
    plain: 'The base level of daily volatility the engine must match.',
  },
  {
    metric: 'Hill tail index, right / left',
    real: '4.25 / 3.18',
    weight: '0.075 each',
    plain:
      'Crashes are heavier-tailed than pumps — downside risk is not a mirror of upside.',
  },
]
