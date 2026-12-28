import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { FlowPart, FlowSplit, ScoredDay, Verdict } from '../src/lib/api'
import { ruleCount, tippedCount, verdictSource } from '../src/lib/flowSplit.ts'

const part = (n_sells: number): FlowPart => ({ n_buys: 0, n_sells, buy_usd: 0, sell_usd: 0, net_usd: 0, flow_ratio: 0 })
const split = (verdict: Verdict, own_verdict: Verdict, automatic = 3): FlowSplit => ({
  own: part(1), automatic: part(automatic), rules: [], verdict, own_verdict, automatic_changed_verdict: verdict !== own_verdict,
})

test('the sentence names the stored verdict and what own decisions alone read', () => {
  assert.equal(verdictSource(split('bearish', 'neutral')), 'Automatic orders tipped the verdict to bearish. Their own decisions alone read neutral.')
  assert.equal(verdictSource(split('neutral', 'bullish')), 'Automatic orders took the verdict back to neutral. Their own decisions alone read bullish.')
  assert.equal(verdictSource(split('bearish', 'bearish')), 'Their own decisions alone give the same verdict: bearish.')
  assert.equal(verdictSource(split('neutral', 'neutral', 0)), 'Every order was somebody’s own decision. The verdict is neutral.')
})

test('a day without a stored note is counted neither as tipped nor in the total', () => {
  const day = (verdict: Verdict, own_verdict?: Verdict | null) => ({ verdict, own_verdict }) as ScoredDay
  const days = [day('bearish', 'neutral'), day('bearish', 'bearish'), day('bullish', null), day('neutral')]
  assert.deepEqual(tippedCount(days), { tipped: 1, noted: 2 })
  assert.deepEqual(tippedCount([]), { tipped: 0, noted: 0 })
})

test('rules are counted in plain words, an unknown one under its stored name', () => {
  assert.equal(ruleCount('stop_loss', 6), '6 stops')
  assert.equal(ruleCount('rebalance_buy', 1), '1 rebalancing order')
  assert.equal(ruleCount('new_rule', 2), '2 new rules')
})
