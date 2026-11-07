import type { CrowdRun } from '../lib/api'
import { TRAP_LABEL } from '../lib/api'
import { coins, num, numSigned, ofN, ratioPctSigned, usd, usdSigned } from '../lib/format'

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
      'How many people bought, sold or held today, out of everyone in the population. Asleep people are stored as holds and counted beside them. Head count says who moved; it says nothing about how much money moved.',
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
    sample: (r) => `${coins(r.market_maker.inventory_units, r.symbol)} · ${usd(r.market_maker.equity_usd)}`,
    tone: 'bullish',
    plain:
      'The computed liquidity provider that takes the other side of every net order. Inventory in coins, cash, equity and the fees it collected — marked to the real close every day.',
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
      'A hidden failure would look like conviction. Printing k of n keeps the head count honest.',
  },
  {
    id: 'asleep',
    label: 'Asleep',
    sample: (r) => ofN(r.heads_asleep, r.n_personas),
    tone: 'neutral',
    plain:
      'People who did not look at the market today. Each person looks with their own probability — higher after a big move or a loss — and the rest are stored as HOLD with no model call. A checklist population has nobody asleep.',
    why:
      'Real crowds are mostly not paying attention. A day when everyone wakes up is itself information, and a hold from someone asleep is not a vote for the status quo.',
  },
  {
    id: 'belief',
    label: 'Belief balance',
    sample: (r) => (r.belief_balance === null ? 'n/a · no belief read' : numSigned(r.belief_balance, 2)),
    tone: 'accent',
    plain:
      'What the people awake said they read in the day, −1 to +1, with the pent-up buying and selling of those who had no cash or coins to act. Published beside the verdict and never counted in it; n/a for a population that answered a checklist.',
    why:
      'Words and money disagree often. When belief leans one way and the money does not move, someone is talking and not trading — and that is worth seeing before trusting either.',
  },
  {
    id: 'reflexes',
    label: 'Reflex orders · deposits',
    sample: (r) => `${r.n_reflex_orders} orders · ${usd(r.deposits_usd)} in`,
    tone: 'neutral',
    plain:
      'Orders placed by code from a person’s own standing rules — a stop, a take-profit target, a DCA schedule, a rebalancing band — before any model was called, and the scheduled deposits that landed today. Deposits are disclosed and never counted as flow or as a gain.',
    why:
      'A stop that sells is a decision the person made weeks ago, not a read of today’s paper. Keeping it apart from judgement keeps both honest, and keeping new cash out of P&L keeps the score honest.',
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
