/**
 * Roadmap milestones for the /roadmap timeline. Source of truth:
 * juve ROADMAP.md and plans 009–014 — validation first, monetization
 * strictly gated on proof. Dates are ship dates from the juve run log.
 */

export type MilestoneStatus = 'shipped' | 'next' | 'gated'

export type Milestone = {
  id: string
  /** Short label shown in the badge, e.g. "Phase 1" or "M2". */
  label: string
  title: string
  status: MilestoneStatus
  body: string
  /** Success criterion — for shipped work, the criterion that was met. */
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
    body: 'The honesty machinery: stylized-facts metrics, an append-only run log, a track-record evaluator that scores every call against honest baselines, and an app — now nine pages — to browse it all. Built before any marketing, on purpose.',
  },
  {
    id: 'm2',
    label: 'M2',
    title: 'Numeric population engine',
    status: 'shipped',
    body: 'The hardest scientific step: scaling from six agents to a full numeric population whose simulated markets behave like real ones — pure numpy, zero LLM calls inside the engine, fully seeded. Includes a "build your own market" playground for testing your own assumptions.',
    criterion:
      'Exit criterion met 2026-07-24: the engine reproduces fat tails and volatility clustering — the signatures of real market data — verified on four independent seed bases, not one lucky run.',
  },
  {
    id: 'm3',
    label: 'M3',
    title: 'Genetic-algorithm calibration',
    status: 'shipped',
    body: 'The engine has ~15 coupled parameters no human can hand-tune. A genetic algorithm searches them — tournament selection (k=2), crossover 0.7, mutation 0.05, elitism 2, warm start — scoring every candidate on the same fixed random seeds, so luck cannot masquerade as fitness. The calibrated parameter set is persisted as an explicit artifact, never silently swapped into the defaults.',
    criterion:
      'Walk-forward gate passed 2026-07-25: the calibrated parameters beat the hand-tuned default on the most recent 150 daily closes — data the search never trained on, scored with fresh seeds.',
  },
  {
    id: 'engine-verdict',
    label: 'Jul 2026',
    title: 'Calibration persistence + daily numeric verdict',
    status: 'shipped',
    body: 'Shipped 2026-07-25. Every calibration run is persisted, and each day the latest walk-forward-validated parameter set — tilted by the day’s news — runs 64 seeded replications at $0 LLM cost. The published verdict is the agreement fraction across those replications, not a single run.',
  },
  {
    id: 'customer-report',
    label: 'Jul 2026',
    title: 'Trilingual customer report (EN / TR / DE)',
    status: 'shipped',
    body: 'Shipped 2026-07-25. A daily behavioral PDF assembled entirely from database rows — the same rows the track record is scored on, so the report can never say more than the record does. English is canonical; Turkish and German are translations of it.',
  },
  {
    id: 'weekly-cadence',
    label: 'Aug 2026',
    title: 'Weekly evaluation cadence + horizon-pinned verdicts',
    status: 'shipped',
    body: 'Shipped 2026-08-01. Every verdict now names its horizon — short-term means the next 1–2 daily closes, medium-term means 1–2 weeks — and a weekly digest scores each closed week: short-term calls at one day, medium-term calls at seven.',
  },
  {
    id: 'weekly-review',
    label: 'Aug 2026',
    title: 'Weekly expert review (narrative + PDF)',
    status: 'shipped',
    body: 'Shipped 2026-08-01. A written weekly review on top of the digest: misses are named by date, pending calls stay pending, and next week’s scenarios are published together with the conditions that would invalidate them.',
  },
  {
    id: 'newspaper-slices',
    label: 'Aug 2026',
    title: 'Daily newspaper with per-archetype slices',
    status: 'shipped',
    body: 'Shipped 2026-08-01. The six-source daily newspaper now runs in production, and each personality archetype reads only its own sections of it — the FOMO trader gets the social pulse, the Methodical Investor gets the macro and regulatory sourcing — while the scenario, market-maker and game-theory layers read the full six-theme digest.',
  },
  {
    id: 'm4',
    label: 'M4',
    title: 'Public launch gate',
    status: 'gated',
    body: 'The public demo goes live only when the track record has real weight behind it. The gate is a checklist, not a feeling — and the track-record clock restarted on 2026-08-01, so the sixty days count from there, not from the earliest run we ever logged.',
    gate: [
      '≥ 60 scored track-record days, counted from 2026-08-01',
      '≥ 25 active demo users',
    ],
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
