/**
 * The crowd chain for the /technology "full chain" diagram, as of plan 019.
 * Source of truth: kzai-finance README ("How a day works") and
 * docs/plans/019-persona-agents.md.
 *
 * `kind` drives the LLM / MATH tag on each diagram stage — the visual form
 * of the "no language model votes on the verdict" rule. A model is called
 * for judgement (Round A, Round B), for words only (the evening groups,
 * the Sunday reflection) and for the analyst note; everything that moves
 * or scores money is arithmetic over stored rows.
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
  prices: { id: 'prices', label: 'Prices', sub: 'daily bar · key-free', kind: 'data' },
  newspaper: { id: 'newspaper', label: 'Daily newspaper', sub: 'global edition · coin desk', kind: 'data' },
  sentiment: { id: 'sentiment', label: 'Sentiment', sub: 'five scores over the digest', kind: 'data' },
  wake: { id: 'wake', label: 'Wake', sub: 'mark · reflexes · attention', kind: 'math' },
  roundA: { id: 'roundA', label: 'Round A', sub: 'early movers · post · DM', kind: 'llm' },
  roundB: { id: 'roundB', label: 'Round B', sub: 'everyone awake · replies', kind: 'llm' },
  ledger: { id: 'ledger', label: 'Ledger', sub: 'capped fill · fee', kind: 'math' },
  aggregate: { id: 'aggregate', label: 'Aggregate', sub: '$ flows · herding ×2', kind: 'math' },
  marketMaker: { id: 'marketMaker', label: 'Market-maker book', sub: 'takes the other side', kind: 'math' },
  payoff: { id: 'payoff', label: 'Payoff matrix', sub: 'forced flow at ±3% · ±5%', kind: 'math' },
  verdict: { id: 'verdict', label: 'Verdict', sub: 'net flow vs margin', kind: 'math' },
  analyst: { id: 'analyst', label: 'Analyst note', sub: 'explains · never votes', kind: 'llm' },
  evening: { id: 'evening', label: 'Evening groups', sub: 'words for tomorrow’s feed', kind: 'llm' },
  reflect: { id: 'reflect', label: 'Sunday reflect', sub: 'weekly beliefs from own ledger', kind: 'llm' },
  audit: { id: 'audit', label: 'Checklist audit', sub: 'would the rule table agree?', kind: 'math' },
  store: { id: 'store', label: 'runs · person-days · messages', sub: 'append-only', kind: 'store' },
}
