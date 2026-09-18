/**
 * "How a day works" — the crowd's day in six steps, for the overview
 * stepper. Source of truth: juve/README.md ("How a day works") and
 * docs/plans/015-ledgered-crowd.md.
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
    id: 'paper',
    title: 'The paper is written',
    plain:
      'Prices refresh and the day’s six-theme newspaper is written from six independent sources, forward-only.',
    detail:
      'Each theme is answered by the search tool best at it, distilled into six nullable sections. A paper is created only for today — a search run later about a past day would leak hindsight.',
  },
  {
    id: 'sentiment',
    title: 'Sentiment is scored',
    plain: 'Five sentiment scores are derived from the paper and stored beside it.',
    detail:
      'Overall, bitcoin, trader, fed and politics — one call over the digest, in the −1…+1 range, and null when the paper is missing rather than a fabricated neutral.',
  },
  {
    id: 'wake',
    title: '36 people wake up',
    plain:
      'Each of the 36 people wakes up with yesterday’s wallet marked to today’s close and reads only the pages their archetype reads.',
    detail:
      'Mark-to-market is arithmetic: unrealized P&L, drawdown, losing streak, regret and mood are computed, not narrated. A FOMO trader gets the social pulse; a methodical investor gets the macro column.',
  },
  {
    id: 'order',
    title: 'Each returns one order',
    plain:
      'Each returns one order and a one-line journal; a person who does not answer holds, and the record says so.',
    detail:
      'The model must name the trigger it acted on or return none. A failed call is stored as a HOLD flagged fallback with the error — never hidden, never retried into a different answer.',
  },
  {
    id: 'ledger',
    title: 'The ledger applies it',
    plain:
      'The ledger applies every order under archetype caps and fees; the market maker takes the other side; the payoff matrix is computed from everyone’s loss tolerance.',
    detail:
      'Money is conserved on every path. The market-maker book is marked daily, and the payoff matrix asks what the crowd’s own rules would force at ±3% and ±5% shocks.',
  },
  {
    id: 'verdict',
    title: 'The verdict is arithmetic',
    plain:
      'The verdict is the net flow as a share of equity against a margin — no model votes; an analyst note explains the numbers afterwards and never changes them.',
    detail:
      'Neutral is a real outcome: unless net flow clears the margin, the day is neutral. The note may only cite figures that appear in its input, and it is stored with the run, append-only.',
  },
]
