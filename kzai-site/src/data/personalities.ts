/**
 * The six archetypes every person belongs to. Since plan 019 each archetype
 * splits into sub-types and every person has a written home folder; those
 * come from the API (`subtype`, `follows`, `tools`, `reflexes`). Only prose
 * lives here — how many people each cohort has, what they hold and which
 * models play them come from `/crowd/people` and `/crowd/record`, never
 * from a constant.
 */

export type ArchetypeId =
  | 'cautious_investor'
  | 'fomo_trader'
  | 'methodical_investor'
  | 'speculator'
  | 'panic_seller'
  | 'whale_accumulator'

export type Tone = 'bearish' | 'bullish' | 'accent' | 'warn' | 'neutral' | 'signature'

export type Archetype = {
  id: ArchetypeId
  label: string
  /** The person-code prefix in the API, e.g. CAUT-01. */
  prefix: string
  /** One-line behavior summary. */
  behavior: string
  /** The named biases, from the config docstring. */
  biases: string
  /** First-person line. */
  innerVoice: string
  /** What the archetype's caps and forced-flow rules mean in practice. */
  rules: string
  tone: Tone
}

export const ARCHETYPES: Archetype[] = [
  {
    id: 'cautious_investor',
    label: 'Cautious Investor',
    prefix: 'CAUT',
    behavior: 'Defensive. Prioritizes capital preservation, holds cash through uncertainty.',
    biases: 'Ambiguity Aversion (Prospect Theory) · Loss Aversion (~2:1 pain-to-gain)',
    innerVoice: "I'd rather miss the move than take the drawdown.",
    rules:
      'Trims holdings when a risk alarm fires — adverse Fed sentiment, a volatility spike — and carries a stop that sells for them when a shock passes their loss tolerance.',
    tone: 'neutral',
  },
  {
    id: 'fomo_trader',
    label: 'FOMO Trader',
    prefix: 'FOMO',
    behavior: 'Chases momentum and social hype. Enters late, prone to buying tops.',
    biases: 'Herd Mentality (Asch, 1951) · Recency Bias · Overconfidence in euphoria',
    innerVoice: "It's already up — I'm getting left behind.",
    rules:
      'Buys a capped share of cash when price and retail chatter run up together; the payoff matrix counts them among the forced buyers on a +3% or +5% shock.',
    tone: 'warn',
  },
  {
    id: 'methodical_investor',
    label: 'Methodical Investor',
    prefix: 'METH',
    behavior: 'Research-driven, long horizon, strict risk limits. Rarely panic-sells.',
    biases: 'Bias-resistant: a disciplined process counters Overconfidence, Herd Mentality and Recency Bias',
    innerVoice: 'The thesis has not changed, so neither has my position.',
    rules:
      'HOLD is the default and the thesis has to change first; the second-largest pool of capital in the crowd, so when it does move, capital herding moves with it.',
    tone: 'accent',
  },
  {
    id: 'speculator',
    label: 'Speculator',
    prefix: 'SPEC',
    behavior: 'Short-term, chart-driven, leveraged. Trades breakouts and momentum.',
    biases: 'Overconfidence Bias · Anchoring Bias (fixates on chart levels)',
    innerVoice: 'The level breaks or it doesn’t — either way I’m sized for it.',
    rules:
      'Trades levels with the tightest loss tolerance and the only leverage above 1×; the first cohort stopped out by a down shock and a standing forced buyer on an up shock.',
    tone: 'signature',
  },
  {
    id: 'panic_seller',
    label: 'Panic Seller',
    prefix: 'PANIC',
    behavior: 'Sells on any negative signal, amplifying drawdowns. Re-enters higher.',
    biases: 'Loss Aversion (Kahneman & Tversky, 1981) · Recency Bias (extrapolates the drop)',
    innerVoice: 'Out now, think later.',
    rules:
      'Dumps a share of holdings when a shock passes their loss tolerance — the forced-sell side of the payoff matrix is where this cohort shows up first.',
    tone: 'bearish',
  },
  {
    id: 'whale_accumulator',
    label: 'Whale / Accumulator',
    prefix: 'WHALE',
    behavior: 'Large capital, strategic entries. Moves markets. Often contrarian to retail.',
    biases: 'Largely bias-immune: profits by exploiting retail Herd Mentality and FOMO',
    innerVoice: 'I accumulate while the crowd is selling.',
    rules:
      'The largest wallets in the crowd, pinned to the strongest models; they accumulate into selling, distribute into rallies, and yesterday’s action is published to everyone else as a whale alert.',
    tone: 'bullish',
  },
]

export const ARCHETYPE_BY_ID: Record<string, Archetype> = Object.fromEntries(
  ARCHETYPES.map((a) => [a.id, a]),
)

/** Label for an archetype id the API sends, falling back to the id itself. */
export function archetypeLabel(id: string): string {
  return ARCHETYPE_BY_ID[id]?.label ?? id
}

/** One brand-kit colour per temperament: cautious sea, FOMO saffron,
    methodical olive, speculator terracotta, panic clay, whale black. */
export const TONE_HEX: Record<Tone, string> = {
  neutral: '#23465a',
  warn: '#e8a93b',
  accent: '#6e7238',
  signature: '#c2552b',
  bearish: '#d9a27e',
  bullish: '#17120e',
}

/** Text that reads on each temperament colour (for initials on a disc). */
export const TONE_INK: Record<Tone, string> = {
  neutral: '#f2e9d8',
  warn: '#17120e',
  accent: '#f2e9d8',
  signature: '#f2e9d8',
  bearish: '#17120e',
  bullish: '#f2e9d8',
}

export function archetypeInk(id: string): string {
  return TONE_INK[ARCHETYPE_BY_ID[id]?.tone ?? 'neutral']
}

export function archetypeHex(id: string): string {
  return TONE_HEX[ARCHETYPE_BY_ID[id]?.tone ?? 'neutral']
}
