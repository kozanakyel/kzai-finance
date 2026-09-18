/**
 * The crowd chain for the /technology "full chain" diagram. Source of
 * truth: juve/README.md ("How a day works") and docs/ARCHITECTURE.md.
 *
 * `kind` drives the LLM / MATH tag on each diagram stage — the visual form
 * of the "no language model votes on the verdict" rule. Only the 36 persona
 * calls and the analyst note touch a model; everything else is arithmetic
 * over stored rows.
 */

export type StageKind = 'data' | 'llm' | 'math' | 'store'

export type PipelineStage = {
  id: string
  label: string
  /** One-line qualifier rendered under the label. */
  sub: string
  kind: StageKind
}

export const STAGES: Record<string, PipelineStage> = {
  prices: { id: 'prices', label: 'Prices', sub: '45-day window · key-free', kind: 'data' },
  newspaper: { id: 'newspaper', label: 'Daily newspaper', sub: 'six themes · six sources', kind: 'data' },
  sentiment: { id: 'sentiment', label: 'Sentiment', sub: 'five scores over the digest', kind: 'data' },
  mtm: { id: 'mtm', label: 'Mark to market', sub: 'P&L · drawdown · mood', kind: 'math' },
  personas: { id: 'personas', label: '36 persona calls', sub: 'trigger · order · journal', kind: 'llm' },
  ledger: { id: 'ledger', label: 'Ledger', sub: 'capped fill at the close · fee', kind: 'math' },
  aggregate: { id: 'aggregate', label: 'Aggregate', sub: '$ flows · herding ×2', kind: 'math' },
  marketMaker: { id: 'marketMaker', label: 'Market-maker book', sub: 'takes the other side', kind: 'math' },
  payoff: { id: 'payoff', label: 'Payoff matrix', sub: 'forced flow at ±3% · ±5%', kind: 'math' },
  verdict: { id: 'verdict', label: 'Verdict', sub: 'net flow vs margin', kind: 'math' },
  analyst: { id: 'analyst', label: 'Analyst note', sub: 'explains · never votes', kind: 'llm' },
  store: { id: 'store', label: 'crowd_runs · persona_days', sub: 'append-only', kind: 'store' },
}
