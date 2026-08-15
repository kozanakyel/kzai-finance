/**
 * Source of truth: juve/ai/config/simulation_config.py (DEFAULT_PERSONALITY_PROFILES)
 * and the "Personality Profiles" table in juve/README.md.
 *
 * population_share values sum to 1.0. capital_share values sum to 1.0.
 * The `biases` strings are lifted from the config docstrings, which cite the
 * behavioral-finance literature the archetype encodes.
 */

export type Personality = {
  id: string
  label: string
  /** Population share of market participants, 0–1. */
  population: number
  /** Share of total market capital, 0–1. */
  capital: number
  riskLabel: string
  riskTolerance: number
  newsSensitivity: number
  technicalSensitivity: number
  sentimentSensitivity: number
  /** One-line behavior summary shown on the card face. */
  behavior: string
  /** The named biases, from the config docstring. */
  biases: string
  /** First-person line shown on the card back. */
  innerVoice: string
  tone: 'bearish' | 'bullish' | 'accent' | 'warn' | 'neutral'
}

export const PERSONALITIES: Personality[] = [
  {
    id: 'fomo_trader',
    label: 'FOMO Trader',
    population: 0.25,
    capital: 0.1,
    riskLabel: 'Very High',
    riskTolerance: 0.85,
    newsSensitivity: 0.95,
    technicalSensitivity: 0.3,
    sentimentSensitivity: 0.9,
    behavior:
      'Chases momentum and social hype. Enters late, prone to buying tops.',
    biases: 'Herd Mentality (Asch, 1951) · Recency Bias · Overconfidence in euphoria',
    innerVoice: "It's already up 12% — I'm getting left behind.",
    tone: 'warn',
  },
  {
    id: 'methodical_investor',
    label: 'Methodical Investor',
    population: 0.2,
    capital: 0.3,
    riskLabel: 'Low',
    riskTolerance: 0.3,
    newsSensitivity: 0.5,
    technicalSensitivity: 0.8,
    sentimentSensitivity: 0.4,
    behavior:
      'Research-driven, long horizon, strict risk limits. Rarely panic-sells.',
    biases:
      'Bias-resistant: a disciplined process counters Overconfidence, Herd Mentality and Recency Bias',
    innerVoice: 'The thesis has not changed, so neither has my position.',
    tone: 'accent',
  },
  {
    id: 'whale_accumulator',
    label: 'Whale / Accumulator',
    population: 0.03,
    capital: 0.35,
    riskLabel: 'Medium',
    riskTolerance: 0.4,
    newsSensitivity: 0.7,
    technicalSensitivity: 0.9,
    sentimentSensitivity: 0.5,
    behavior:
      'Large capital, strategic entries. Moves markets. Often contrarian to retail.',
    biases: 'Largely bias-immune: profits by exploiting retail Herd Mentality and FOMO',
    innerVoice: 'I accumulate while the crowd is selling.',
    tone: 'bullish',
  },
  {
    id: 'cautious_investor',
    label: 'Cautious Investor',
    population: 0.3,
    capital: 0.15,
    riskLabel: 'Very Low',
    riskTolerance: 0.15,
    newsSensitivity: 0.6,
    technicalSensitivity: 0.5,
    sentimentSensitivity: 0.5,
    behavior:
      'Defensive. Prioritizes capital preservation, holds cash through uncertainty.',
    biases: 'Ambiguity Aversion (Prospect Theory) · Loss Aversion (~2:1 pain-to-gain)',
    innerVoice: "I'd rather miss the move than take the drawdown.",
    tone: 'neutral',
  },
  {
    id: 'speculator',
    label: 'Speculator',
    population: 0.15,
    capital: 0.07,
    riskLabel: 'Very High',
    riskTolerance: 0.9,
    newsSensitivity: 0.4,
    technicalSensitivity: 0.95,
    sentimentSensitivity: 0.6,
    behavior:
      'Short-term, chart-driven, leveraged. Trades breakouts and momentum.',
    biases: 'Overconfidence Bias · Anchoring Bias (fixates on chart levels)',
    innerVoice: 'The level breaks or it doesn’t — either way I’m sized for it.',
    tone: 'accent',
  },
  {
    id: 'panic_seller',
    label: 'Panic Seller',
    population: 0.07,
    capital: 0.03,
    riskLabel: 'Extreme',
    riskTolerance: 0.95,
    newsSensitivity: 0.9,
    technicalSensitivity: 0.2,
    sentimentSensitivity: 0.95,
    behavior:
      'Sells on any negative signal, amplifying drawdowns. Re-enters higher.',
    biases:
      'Loss Aversion (Kahneman & Tversky, 1981) · Recency Bias (extrapolates the drop)',
    innerVoice: 'Out now, think later.',
    tone: 'bearish',
  },
]

/** Editorial ink-and-terracotta palette — matches the paper theme tokens. */
export const TONE_HEX: Record<Personality['tone'], string> = {
  bearish: '#a4462b',
  bullish: '#4a7c47',
  accent: '#57554c',
  warn: '#c2764f',
  neutral: '#8a887f',
}
