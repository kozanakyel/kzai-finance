/**
 * "How a day works" — the crowd's day in five plain steps, for the overview
 * stepper. The nine-step technical chain lives on /technology
 * (`fullPipeline.ts`). Source of truth: kzai-finance README ("How a day
 * works") and docs/plans/019-persona-agents.md.
 */

export type PipelineStep = {
  id: string
  title: string
  /** One-sentence plain-language summary, shown prominently. */
  plain: string
  /** Supporting detail, shown smaller. */
  detail: string
}

export const PIPELINE: PipelineStep[] = [
  {
    id: 'wake',
    title: 'The crowd wakes up',
    plain:
      'Yesterday’s wallets are marked to the close, the day’s paper is on the table, and each person decides whether today is worth a look.',
    detail:
      'Before any model is called, code does the chores: stops and take-profit targets fire, scheduled deposits and DCA buys land, portfolios rebalance. Attention is a person’s own probability — higher on big moves or after a loss — so about a third sleep through an ordinary day and are stored as such.',
  },
  {
    id: 'talk',
    title: 'They read, talk and decide',
    plain:
      'The early movers go first and post what they see; everyone else awake reads them, looks things up, and replies with a decision of their own.',
    detail:
      'Each person argues from their own pages, memory and voice. They may call up to four read-only tools — a section, a price history, their own ledger, the feed, a web search. The answer names its evidence, a read of the day and a conviction; a validator checks every quote and number, and an ungrounded answer becomes a flagged hold.',
  },
  {
    id: 'ledger',
    title: 'The ledger fills what it can',
    plain:
      'Every order passes the ledger under caps and a fee; the market-maker book takes the other side; the payoff matrix asks what a shock would force.',
    detail:
      'Money is conserved on every path. Deposits are disclosed and never counted as flow. The book is marked daily, and the matrix is computed from everyone’s own stops at ±3% and ±5%.',
  },
  {
    id: 'verdict',
    title: 'Money decides, words sit beside it',
    plain:
      'The verdict is net flow against a margin — pure arithmetic over filled orders. What the crowd believes is published next to it, marked as opinion.',
    detail:
      'No language model votes. Belief balance and pent-up demand — what people without cash would have done — are shown beside the verdict and never counted as money. One analyst note then explains the numbers and may not change them.',
  },
  {
    id: 'evening',
    title: 'Evening talk, Sunday reflection',
    plain:
      'After the close the groups write tomorrow’s feed; on Sundays each person reflects on their own ledger and writes the beliefs they carry into next week.',
    detail:
      'Every run also stores whether the old rule table would have given the same orders — the checklist audit — so the change from rules to judgement stays measurable, day by day.',
  },
]
