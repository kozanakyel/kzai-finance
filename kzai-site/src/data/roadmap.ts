/**
 * Roadmap milestones for the /roadmap timeline. Source of truth:
 * juve/README.md ("Toward a more realistic simulation") and the
 * 2026-08-14 reality audit. The timeline pivots on the 2026-08-15 reset:
 * what shipped before it, what the audit measured, and the five development
 * priorities the audit pointed to.
 */

export type MilestoneStatus = 'shipped' | 'reset' | 'next'

export type Milestone = {
  id: string
  /** Short label shown in the badge, e.g. "Jul 2026" or "Priority 1". */
  label: string
  title: string
  status: MilestoneStatus
  body: string
  /** Measured outcome — for closed work, what the record actually says. */
  outcome?: string
}

export const MILESTONES: Milestone[] = [
  {
    id: 'simulation-chain',
    label: '2026',
    title: 'The behavioral simulation chain',
    status: 'shipped',
    body: 'Six capital-weighted archetypes read the day in character, a simulated market maker asks where liquidity would get hunted, a game theorist asks who profits each way, and a pure-math weighted vote — zero LLM calls — produces the verdict. Nine LLM calls a day, ~$0.12 per symbol, one append-only row per run.',
  },
  {
    id: 'apparatus',
    label: '2026',
    title: 'The measurement apparatus',
    status: 'shipped',
    body: 'Built before any marketing, on purpose: append-only persistence, no backfill, nullable-never-invented statistics, and hit rates that always print their denominator. This is the component the audit later proved was the only one that unambiguously worked.',
  },
  {
    id: 'newspaper',
    label: 'Aug 2026',
    title: 'Daily newspaper with per-archetype slices',
    status: 'shipped',
    body: 'Shipped 2026-08-01. Six themed queries route to six search tools, distilled into a six-section daily paper — and each archetype reads only its own sections. The FOMO trader literally cannot see the macro column. Differential information exposure became a manipulable experimental variable, not a metaphor.',
  },
  {
    id: 'v1-window',
    label: 'Jul–Aug',
    title: 'The v1 observation window',
    status: 'shipped',
    body: '31 runs between 2026-07-13 and 2026-08-13, every verdict persisted before its outcome existed, then audited in full against realized closes.',
    outcome:
      'Measured 2026-08-14: 23.3% directional accuracy at one day (7/30) against 56.7% for always-NEUTRAL; 0 of 21 signal correlations significant; 0 of 16 confident calls correct. An honest negative result — published as a paper, not buried.',
  },
  {
    id: 'reset',
    label: '2026-08-15',
    title: 'The reset: core = the simulation, nothing else',
    status: 'reset',
    body: 'Acting on the audit, the project was cut back to the daily simulation chain. Removed outright: the XGBoost prediction model, the numeric population engine, the GA calibration and its walk-forward gate, engine versioning, and the standalone news feed — each because it measurably carried no information, not because it was unfinished. The stored record restarted from zero under the clean schema, and the v1 post-mortem went out as a paper the same day.',
  },
  {
    id: 'unfreeze',
    label: 'Priority 1',
    title: 'Unfreeze the heavy agents',
    status: 'next',
    body: 'The audit’s sharpest structural finding: the Methodical Investor chose HOLD in 31 of 31 runs, and the Whale — 35% of all price impact — moved once. A population whose largest member never acts cannot transmit information. Prompt and decision-rule work to give every cohort a genuine action distribution comes first.',
  },
  {
    id: 'no-signal',
    label: 'Priority 2',
    title: 'A real "no signal" branch',
    status: 'next',
    body: 'Six LLM minds always produce opinions, and the weighted vote converts opinions into direction. The vote needs the structural ability to say "nothing is happening today" with real probability mass — the honest answer on most days of a flat market.',
  },
  {
    id: 'fidelity',
    label: 'Priority 3',
    title: 'The fidelity experiment',
    status: 'next',
    body: 'Hold the market constant, swap one newspaper section, and measure which archetypes move. The per-archetype slices make differential information exposure a controlled variable — turning narrated biases ("you are sensitive to social hype") into measured ones.',
  },
  {
    id: 'chain-memory',
    label: 'Priority 4',
    title: 'Chain memory across days',
    status: 'next',
    body: 'Today each day stands alone. Carrying yesterday’s stances gives the population state — anchoring, disposition effects, and a "what changed since yesterday" delta that means something.',
  },
  {
    id: 'grounded-fractions',
    label: 'Priority 5',
    title: 'Grounded population and capital fractions',
    status: 'next',
    body: 'The population and capital shares are reasoned defaults. On-chain wealth-cohort data — supply by balance bands, entity-adjusted — can turn them into measured, slowly-refreshed quantities. The population becomes an observation, not an assumption.',
  },
]
