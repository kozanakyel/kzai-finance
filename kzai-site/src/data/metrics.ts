/**
 * Plain-language explainers for every number a visitor sees on the
 * SimulationResult verdict card. The sample values deliberately match the
 * PressureHub hero diagram (0.62 pressure, +0.67 / −0.20 herding,
 * confidence 0.71) so the diagram and this section explain each other.
 */

export type MetricExplainer = {
  id: string
  label: string
  /** Example value, rendered large in mono. */
  sample: string
  tone: 'bullish' | 'bearish' | 'accent' | 'warn' | 'neutral'
  /** What the number literally means. */
  plain: string
  /** Why a trader should care. */
  why: string
}

export const METRICS: MetricExplainer[] = [
  {
    id: 'pressure',
    label: 'Market pressure',
    sample: '0.62',
    tone: 'bullish',
    plain:
      'The capital-weighted sum of what all six agents want to do, on a 0-to-1 scale. 0.5 is neutral; 0.62 means net buying pressure — modestly bullish, not a certainty.',
    why:
      'It tells you how hard the market is being pushed and by how much money — not just which way the crowd is shouting.',
  },
  {
    id: 'herding-headcount',
    label: 'Herding · headcount',
    sample: '+0.67',
    tone: 'bullish',
    plain:
      'How aligned the participants are by number of people, from −1 (everyone selling) to +1 (everyone buying). +0.67 means most people lean the same way.',
    why:
      'A crowded trade by headcount is where FOMO lives — and where the fuel for a squeeze builds up.',
  },
  {
    id: 'herding-capital',
    label: 'Herding · capital',
    sample: '−0.20',
    tone: 'bearish',
    plain:
      'The same alignment measure, but weighted by money instead of people. −0.20 means the big capital is quietly leaning the other way.',
    why:
      'When crowd and capital point in opposite directions, somebody is being set up. That divergence is the raw material of a trap.',
  },
  {
    id: 'confidence',
    label: 'Confidence',
    sample: '0.71',
    tone: 'accent',
    plain:
      'How strongly the simulation stands behind its own bias, from 0 to 1. It falls when the agents disagree or the evidence is mixed.',
    why:
      'Because it has to earn trust: in the v1 window this score was anti-calibrated — 0 of 16 calls above 0.2 were correct — which is why calibration is now scored and published rather than assumed.',
  },
  {
    id: 'trap-probability',
    label: 'Trap probability',
    sample: '0.34',
    tone: 'warn',
    plain:
      'The estimated chance that the obvious move is bait — a bull or bear trap where the breakout reverses after pulling the crowd in.',
    why:
      'This is the "exit liquidity" alarm. High trap probability means the setup mostly benefits whoever is on the other side of your order.',
  },
  {
    id: 'invalidation',
    label: 'Invalidation condition',
    sample: 'close < $58.2k',
    tone: 'neutral',
    plain:
      'The specific, checkable condition under which today’s read is wrong — every result ships with one, plus a risk warning.',
    why:
      'It replaces "trust us" with "here is exactly where to stop trusting this". No exit framing, no verdict.',
  },
]
