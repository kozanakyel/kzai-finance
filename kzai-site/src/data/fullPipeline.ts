/**
 * The complete daily simulation chain for the /technology "full chain"
 * diagram. Source of truth: juve/README.md (Simulation Pipeline +
 * Simulation Data Flow) and juve/docs/ROADMAP.md §3.
 *
 * `kind` drives the AGENT / MATH tag on each diagram stage. Every stage is
 * an agent in the codebase; the tag separates the ones that reason through
 * an LLM from the deterministic ones — the visual form of the "math layers
 * never call an LLM" engineering rule.
 */

export type StageKind = 'data' | 'agent' | 'math'

export type PipelineStage = {
  id: string
  label: string
  /** One-line qualifier rendered under the label. */
  sub: string
  kind: StageKind
}

export const STAGES: Record<string, PipelineStage> = {
  newspaper: {
    id: 'newspaper',
    label: 'Daily Newspaper',
    sub: 'six sources, triangulated',
    kind: 'data',
  },
  snapshot: {
    id: 'snapshot',
    label: 'Market Snapshot',
    sub: 'prices · sentiment · XGBoost',
    kind: 'data',
  },
  oracle: {
    id: 'oracle',
    label: 'Scenario Oracle',
    sub: '3–5 weighted futures',
    kind: 'agent',
  },
  population: {
    id: 'population',
    label: 'Population pressure',
    sub: 'capital-weighted · no LLM call',
    kind: 'math',
  },
  marketMaker: {
    id: 'marketMaker',
    label: 'Market Maker',
    sub: 'liquidity hunt zones',
    kind: 'agent',
  },
  gameTheorist: {
    id: 'gameTheorist',
    label: 'Game Theorist',
    sub: 'trap 0.34 · who profits?',
    kind: 'agent',
  },
  verdict: {
    id: 'verdict',
    label: 'Simulation Result',
    sub: 'weighted vote — no LLM',
    kind: 'math',
  },
}

/**
 * Final bias vote weights (SimulationReportAgent). Must match
 * juve/README.md "Final Bias Vote" table.
 */
export const VOTE_WEIGHTS = {
  population: 0.4,
  gameTheory: 0.35,
  marketMaker: 0.25,
} as const
