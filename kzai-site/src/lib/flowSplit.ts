import type { FlowSplit, ScoredDay } from './api'

/** The rules as stored, as the page names one of their orders. */
const RULE: Record<string, string> = {
  stop_loss: 'stop',
  take_profit: 'profit target',
  rebalance_sell: 'rebalancing order',
  rebalance_buy: 'rebalancing order',
  dip_buy: 'dip buy',
  dca: 'scheduled buy',
  holder_rally: 'rally sale',
  holder_give_up: 'give-up sale',
}

/** "profit target". A rule the page does not know keeps its stored name. */
export const ruleName = (rule: string): string => RULE[rule] ?? rule.replace(/_/g, ' ')

/** "6 stops", "1 rebalancing order". */
export const ruleCount = (rule: string, n: number): string => `${n} ${ruleName(rule)}${n === 1 ? '' : 's'}`

/** Where the day's verdict came from, in one or two sentences. */
export function verdictSource(s: FlowSplit): string {
  if (s.automatic_changed_verdict) {
    return s.verdict === 'neutral'
      ? `Automatic orders took the verdict back to neutral. Their own decisions alone read ${s.own_verdict}.`
      : `Automatic orders tipped the verdict to ${s.verdict}. Their own decisions alone read ${s.own_verdict}.`
  }
  if (s.automatic.n_buys + s.automatic.n_sells === 0) return `Every order was somebody’s own decision. The verdict is ${s.verdict}.`
  return `Their own decisions alone give the same verdict: ${s.verdict}.`
}

/** How many days read differently without the automatic orders, out of the days
 *  that carry the note (old crowds stored no order source). */
export function tippedCount(days: ScoredDay[]): { tipped: number; noted: number } {
  const noted = days.filter((d) => d.own_verdict)
  return { tipped: noted.filter((d) => d.own_verdict !== d.verdict).length, noted: noted.length }
}
