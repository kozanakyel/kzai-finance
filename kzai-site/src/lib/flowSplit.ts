import type { FlowSplit, ScoredDay } from './api'

/** The rules as stored, in the words the page uses. */
const RULE: Record<string, string> = {
  stop_loss: 'stop',
  take_profit: 'profit target',
  rebalance_sell: 'rebalancing',
  rebalance_buy: 'rebalancing',
  dip_buy: 'dip buy',
  dca: 'scheduled buy',
}

export const ruleLabel = (rule: string): string => RULE[rule] ?? rule.replace(/_/g, ' ')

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

/** The scored days whose verdict reads differently without the automatic orders. */
export function tippedDays(days: ScoredDay[]): ScoredDay[] {
  return days.filter((d) => d.own_verdict && d.own_verdict !== d.verdict)
}
