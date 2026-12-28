import type { CrowdScorecard, CrowdTrackRecord } from './api'

/**
 * The crowd's calls next to rules that need no crowd, over the scorecard's own days.
 *
 * - sameDays: saying "down" on exactly the days the crowd picked a side, scored
 *   the way its calls are, by sign at the next close.
 * - allDays: saying "neutral" every day. That is only a fair question on the ±band
 *   scoring (up, down or in between), so the crowd is scored the same way beside it.
 * - days/calls: how often the crowd picked a side at all.
 *
 * Counts, never rates: the page prints each one with its denominator.
 */
export type CallCounts = {
  /** all | live | replay */
  scope: string
  days: number
  calls: number
  hits: number
  alwaysDown: number
  bandHits: number
  alwaysNeutral: number
}

export function callCounts(card: CrowdScorecard): CallCounts[] {
  const band = card.neutral.band_pct
  const count = (scope: string): CallCounts => {
    const days = scope === 'all' ? card.days : card.days.filter((d) => d.mode === scope)
    const calls = days.filter((d) => d.verdict !== 'neutral')
    const box = (move: number) => (move > band ? 'bullish' : move < -band ? 'bearish' : 'neutral')
    return {
      scope,
      days: days.length,
      calls: calls.length,
      hits: calls.filter((d) => d.hit).length,
      alwaysDown: calls.filter((d) => d.next_move_pct < 0).length,
      bandHits: days.filter((d) => box(d.next_move_pct) === d.verdict).length,
      alwaysNeutral: days.filter((d) => box(d.next_move_pct) === 'neutral').length,
    }
  }
  return [count('all'), ...modesOf(card).map(count)]
}

/** The modes to print apart, live first. Empty when every day was run the same way. */
function modesOf(card: CrowdScorecard): string[] {
  const modes = [...new Set(card.days.map((d) => d.mode))].sort()
  return modes.length > 1 ? modes : []
}

/** The crowd's money beside the passive wallet with its average share of the coin.
 *  Undefined when the API does not serve it for that scope. */
export function exposureOf(record: CrowdTrackRecord, scope: string) {
  return record.exposure?.find((e) => e.scope === scope)
}

/** Below this many calls the page says the count is too small to read. The same
 *  floor the record uses for days. */
export const FEW_CALLS = 30
