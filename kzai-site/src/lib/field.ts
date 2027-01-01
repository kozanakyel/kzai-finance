import type { Activity, Close } from './brief.ts'

export function reading(ratio: number, margin: number) {
  return ratio > margin ? 'bullish' : ratio < -margin ? 'bearish' : 'neutral'
}

export function counts(ratios: number[], margin: number) {
  const labels = { bullish: 0, bearish: 0, neutral: 0 }
  for (const ratio of ratios) if (Number.isFinite(ratio)) labels[reading(ratio, margin)]++
  return labels
}

const list = (parts: [number, string][]) => parts.filter(([n]) => n > 0).map(([n, label]) => `${n} ${label}`).join(' · ')
const one = (n: number, single: string, many = single + 's') => `${n} ${n === 1 ? single : many}`

/** Tomorrow's outlook in words. Someone asleep or without an answer is never counted as neutral. */
export function outlookOf(people: Activity['people']) {
  const n = (v: string) => people.filter(p => p.outlook_tomorrow === v).length
  const down = n('down'), up = n('up'), other = n('flat') + n('unsure') + n('not_my_horizon')
  const silent = people.filter(p => !p.outlook_tomorrow)
  const asleep = silent.filter(p => p.order_source === 'asleep').length
  return {
    title: down + up === 0 ? 'Nobody named a direction' : `${down} down, ${up} up`,
    detail: list([[n('unsure'), 'unsure'], [n('flat'), 'flat'], [n('not_my_horizon'), 'outside their horizon'],
      [asleep, 'asleep'], [silent.length - asleep, 'not asked or no answer']]),
    bar: [down, up, other, silent.length],
  }
}

/** What cleared at the close. The run alone is enough for the counts; who chose to hold needs the people. */
export function tradesOf(run: Close, day?: Activity) {
  const { heads_buy: buys, heads_sell: sells, heads_hold: held, heads_asleep: asleep } = run
  const chose = day?.people.filter(p => p.action === 'HOLD' && p.order_source === 'decision').length
  const automatic = day?.people.filter(p => p.action !== 'HOLD' && p.order_source !== 'decision').length ?? 0
  const waiting = list([chose === undefined ? [held - asleep, 'held'] : [chose, 'chose to hold'], [asleep, 'asleep']])
  if (buys + sells === 0) return { title: 'No trades today', detail: waiting, bar: null }
  return {
    title: `${buys} bought, ${sells} sold`,
    detail: [waiting, automatic > 0 && one(automatic, 'automatic trade')].filter(Boolean).join(' · '),
    bar: [sells, buys, held - asleep, asleep],
  }
}

/** Net flow in words. Zero net flow with trades is a balance, not a day without trades. */
export function flowOf(run: Close) {
  const official = `Official reading: ${run.verdict} at ±${run.verdict_margin * 100}%.`
  if (run.heads_buy + run.heads_sell === 0) return { title: 'No money moved', detail: official }
  const side = run.flow_ratio > 0 ? 'Net buying.' : run.flow_ratio < 0 ? 'Net selling.' : 'Purchases and sales balanced out.'
  return { title: `${percent(run.flow_ratio)} of equity`, detail: `${side} ${official}` }
}

export function percent(ratio: number) {
  return (ratio > 0 ? '+' : ratio < 0 ? '−' : '') + Math.abs(100 * ratio).toFixed(3) + '%'
}
