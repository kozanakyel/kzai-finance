import type { CrowdRun } from '../lib/api'
import { TRAP_LABEL } from '../lib/api'
import { btc, num, ofN, ratioPctSigned, usd, usdSigned } from '../lib/format'

/**
 * Plain-language explainers for the crowd's numbers. The sample value of
 * each one is pulled from the day's run — never typed — so the explainer
 * and the verdict card always agree.
 */

export type MetricExplainer = {
  id: string
  label: string
  /** The live example, rendered large in mono. */
  sample: (run: CrowdRun) => string
  tone: 'bullish' | 'bearish' | 'accent' | 'warn' | 'neutral'
  /** What the number literally means. */
  plain: string
  /** Why a reader should care. */
  why: string
}

export const METRICS: MetricExplainer[] = [
  {
    id: 'verdict',
    label: 'Verdict',
    sample: (r) => `${r.verdict} · ${ratioPctSigned(r.flow_ratio)} vs ±${ratioPctSigned(r.verdict_margin).replace('+', '')}`,
    tone: 'accent',
    plain:
      'Net order flow — dollars bought minus dollars sold — as a share of the crowd’s total equity, compared with a fixed margin. Above the margin is bullish, below its negative is bearish, and everything in between is neutral.',
    why:
      'Neutral is a real outcome with real probability mass. The v1 chain could not say "nothing is happening today"; this one says it whenever the money does not move.',
  },
  {
    id: 'heads',
    label: 'Heads · buy / sell / hold',
    sample: (r) => `${r.heads_buy} / ${r.heads_sell} / ${r.heads_hold}`,
    tone: 'neutral',
    plain:
      'How many of the 36 people bought, sold or held today. Head count says who moved; it says nothing about how much money moved.',
    why:
      'Fourteen buyers can be outweighed by one seller. Reading heads next to net flow is how you see a crowd that is loud but poor.',
  },
  {
    id: 'herding',
    label: 'Herding · headcount vs capital',
    sample: (r) => `${num(r.headcount_herding, 3)} · ${num(r.capital_herding, 3)}`,
    tone: 'warn',
    plain:
      'Two alignment gauges. Headcount herding asks how one-sided the people are; capital herding asks how one-sided the money is. Both are null — shown as n/a — on a day when nobody trades, because alignment of nothing is not zero.',
    why:
      'When headcount is low and capital is high, the big wallets sat still while the small ones moved. That divergence is where a trap starts.',
  },
  {
    id: 'trap-side',
    label: 'Trap side',
    sample: (r) => TRAP_LABEL[r.trap_side],
    tone: 'bearish',
    plain:
      'Which side the payoff matrix says is exposed. The matrix asks what the crowd’s own loss tolerances would force at −5%, −3%, +3% and +5% shocks; whichever direction carries more forced flow is the side that gets squeezed.',
    why:
      'It replaces a narrated guess with a computed one: the dollars and the number of people who would be forced to act are printed beside it.',
  },
  {
    id: 'market-maker',
    label: 'Market-maker book',
    sample: (r) => `${btc(r.market_maker.inventory_btc)} · ${usd(r.market_maker.equity_usd)}`,
    tone: 'bullish',
    plain:
      'The computed liquidity provider that takes the other side of every net order. Inventory in BTC, cash, equity and the fees it collected — marked to the real close every day.',
    why:
      'The book profits when the crowd is wrong. Its P&L is one of the primary scores, because a crowd that a market maker can farm is not behaving like a real one.',
  },
  {
    id: 'fallbacks',
    label: 'Fallbacks',
    sample: (r) => ofN(r.n_fallback, r.n_personas),
    tone: 'neutral',
    plain:
      'People whose model call failed today. A failed call is stored as a HOLD flagged fallback with the reason — it is never dropped from the head count and never re-asked.',
    why:
      'A hidden failure would look like conviction. Printing k of 36 keeps the head count honest.',
  },
  {
    id: 'net-flow',
    label: 'Net flow · gross flow',
    sample: (r) => `${usdSigned(r.net_flow_usd)} · ${usd(r.gross_flow_usd)}`,
    tone: 'accent',
    plain:
      'Net flow is buys minus sells in dollars; gross flow is buys plus sells. Gross flow over equity is the activity ratio — how much of the crowd’s money changed hands, regardless of direction.',
    why:
      'Activity is scored against how far the market actually moved. A crowd that trades hardest on the quiet days is telling you something about itself.',
  },
]
