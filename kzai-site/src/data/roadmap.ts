/**
 * Roadmap milestones for the /roadmap timeline. Source of truth:
 * juve ROADMAP.md — validation first, monetization strictly gated on proof.
 */

export type MilestoneStatus = 'shipped' | 'next' | 'gated'

export type Milestone = {
  id: string
  /** Short label shown in the badge, e.g. "Phase 1" or "M2". */
  label: string
  title: string
  status: MilestoneStatus
  body: string
  /** Success criterion for in-progress work. */
  criterion?: string
  /** Explicit gate conditions that must pass before this starts. */
  gate?: string[]
}

export const MILESTONES: Milestone[] = [
  {
    id: 'phase-1',
    label: 'Phase 1',
    title: 'Daily research report',
    status: 'shipped',
    body: 'A Bloomberg-style, fully cited daily report: price data, six-source news, sentiment and an XGBoost model, compiled into Markdown and PDF. Institutional-grade research at a retail cost.',
  },
  {
    id: 'phase-2',
    label: 'Phase 2',
    title: 'Behavioral market simulation',
    status: 'shipped',
    body: 'The six personality agents, capital-weighted population pressure, and the game-theory / market-maker layer — producing a daily SimulationResult with bias, confidence, trap probability and an invalidation condition.',
  },
  {
    id: 'phase-3a',
    label: 'Phase 3A',
    title: 'Validation layer',
    status: 'shipped',
    body: 'The honesty machinery: stylized-facts metrics, an append-only run log, a track-record evaluator that scores every call against honest baselines, and a five-page app to browse it all. Built before any marketing, on purpose.',
  },
  {
    id: 'm2',
    label: 'M2',
    title: 'Numeric population engine',
    status: 'next',
    body: 'The hardest scientific step: scaling from six agents to a full numeric population whose simulated markets behave like real ones. Includes a "build your own market" playground for testing your own assumptions.',
    criterion:
      'Success is defined statistically: the engine must reproduce fat tails and volatility clustering — the signatures of real market data.',
  },
  {
    id: 'm3',
    label: 'M3',
    title: 'Genetic-algorithm calibration',
    status: 'gated',
    body: 'The engine has ~15 coupled parameters no human can hand-tune. A genetic algorithm searches them, scoring each candidate by how statistically real its simulated market looks against actual BTC — then validates the winner walk-forward, on data it never trained on.',
    criterion:
      'Calibrated parameters beat hand-tuned defaults out-of-sample — not just on the window they were fitted to.',
    gate: ['M2 realism criterion met'],
  },
  {
    id: 'm4',
    label: 'M4',
    title: 'Public launch gate',
    status: 'gated',
    body: 'The public demo goes live only when the track record has real weight behind it. The gate is a checklist, not a feeling.',
    gate: ['≥ 60 scored track-record days', '≥ 25 active demo users'],
  },
  {
    id: 'm5-m6',
    label: 'M5–M6',
    title: 'Monetization experiments',
    status: 'gated',
    body: 'Waitlist, premium reports and a paid tier — but only if the launch gate passes. If the track record isn’t good enough to publish, it isn’t good enough to sell.',
    gate: ['M4 gate passed'],
  },
]
