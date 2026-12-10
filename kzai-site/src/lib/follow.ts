import type { CrowdScorecard } from './api'

/**
 * Two hypothetical people who never think for themselves and only act on the
 * crowd's daily call, drawn on the same money as the hold line. A day's call
 * decides where they sit for the move to the next close; close to close, no
 * fees or slippage.
 *
 * - upOnly: buys after an "up" call and holds for one day; any other day in cash.
 * - every: buys on "up", sells on "down"; on "neutral" keeps yesterday's
 *   position. Starts in cash and enters on the first "up".
 */
export type Follower = { values: number[]; daysIn: number }
export type FollowLines = { upOnly: Follower; every: Follower; days: number }

export function followLines(dates: string[], hold: number[], card: CrowdScorecard | null): FollowLines | null {
  if (!card || dates.length < 2 || dates.length !== hold.length) return null
  const verdict = new Map(card.days.map((d) => [d.date, d.verdict]))
  // A line the crowd's calls cannot back is not drawn at all.
  const known = dates.slice(0, -1).filter((d) => verdict.has(d)).length
  if (known < (dates.length - 1) * 0.9) return null
  const upOnly: Follower = { values: [hold[0]], daysIn: 0 }
  const every: Follower = { values: [hold[0]], daysIn: 0 }
  let holding = false
  for (let i = 1; i < dates.length; i++) {
    const move = hold[i - 1] ? hold[i] / hold[i - 1] - 1 : 0
    const call = verdict.get(dates[i - 1]) ?? 'neutral'
    const upIn = call === 'bullish'
    holding = call === 'bullish' ? true : call === 'bearish' ? false : holding
    upOnly.values.push(upOnly.values[i - 1] * (upIn ? 1 + move : 1))
    every.values.push(every.values[i - 1] * (holding ? 1 + move : 1))
    if (upIn) upOnly.daysIn++
    if (holding) every.daysIn++
  }
  return { upOnly, every, days: dates.length - 1 }
}

/** Brand v2: the crowd in KZAI's sea, the two followers in saffron and light sea, holding in ink. */
export const LINE = {
  crowd: '#23465a',
  hold: '#111111',
  every: '#6fa3bf',
  upOnly: '#b9781c',
} as const

export function pctOf(series: number[]): number {
  return series[0] ? (series[series.length - 1] / series[0] - 1) * 100 : 0
}
