export function reading(ratio: number, margin: number) {
  return ratio > margin ? 'bullish' : ratio < -margin ? 'bearish' : 'neutral'
}

export function counts(ratios: number[], margin: number) {
  const labels = { bullish: 0, bearish: 0, neutral: 0 }
  for (const ratio of ratios) if (Number.isFinite(ratio)) labels[reading(ratio, margin)]++
  return labels
}
