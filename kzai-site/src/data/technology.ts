/**
 * The engineering rules that keep the crowd honest, printed on
 * /how-it-works: a one-line `short` on the card, the full `plain` on open.
 * Source of truth: the kzai-finance README and code.
 */

export type EngineeringRule = {
  id: string
  term: string
  /** One line for the card. */
  short: string
  plain: string
  featured?: boolean
}

export const ENGINEERING_RULES: EngineeringRule[] = [
  {
    id: 'dependency-direction',
    short: 'Inputs → crowd → scoring. No layer can reach back and adjust the layer that feeds it.',
    term: 'Enforced dependency direction',
    plain:
      'Data flows one way: inputs → crowd → scoring. No layer can reach back and adjust the layer that feeds it — so results can never quietly influence their own inputs.',
  },
  {
    id: 'reflexes-first',
    short: 'A standing rule fires in code before any model is called.',
    term: 'Reflexes run before judgement',
    plain:
      'A stop, a target, a DCA schedule or a rebalancing band is the person’s own standing rule, so it fires in code before any model is called and is stored with its name. The model is never asked to pretend it noticed.',
  },
  {
    id: 'grounded',
    short: 'Every quote and every number is checked; an answer the validator cannot place never trades.',
    term: 'Every judgement is grounded or it is a hold',
    plain:
      'A decision must name its evidence: a sentence from the person’s own pages or a post, a number from a named input field. The validator checks each one; an answer it cannot place becomes a flagged hold, never a trade.',
    featured: true,
  },
  {
    id: 'no-vote',
    short: 'Net flow against a margin, from filled orders.',
    term: 'No language model votes on the verdict',
    plain:
      'The verdict is net flow against a margin, computed from filled orders. What the crowd believes is published beside it, marked as opinion, and is never counted. The analyst note is written afterwards from the numbers and may not contain a figure that is not in its input.',
    featured: true,
  },
  {
    id: 'ledger',
    short: 'Capped, filled at the close, fee charged, money conserved; a stored day replays at $0.',
    term: 'Every order passes the ledger',
    plain:
      'A model returns an order, not a trade. The ledger caps it, fills it at the close, charges the fee and marks the wallet. Deposits are disclosed and never counted as flow or as gain. Money is conserved; a stored day replays at $0, and a replay never searches the web again.',
  },
  {
    id: 'audit',
    short: 'The 22-predicate rule table still runs, silently, and records whether it would have agreed.',
    term: 'The old rules are kept as an audit',
    plain:
      'Before people decided by judgement, every stored decision could be reproduced by a 22-predicate rule table. That table still runs, silently, and each day records whether it would have given the same orders — so the move from rules to judgement is measured, not asserted.',
  },
]
