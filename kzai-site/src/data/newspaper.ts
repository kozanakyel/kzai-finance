/**
 * Content for the NewspaperAgent diagram on /technology. Source of truth:
 * juve/README.md "NewspaperAgent — Multi-Source Search Reliability Engine"
 * (six query categories, one dedicated search tool each, results
 * triangulated into a single daily paper).
 */

export type NewsSource = {
  id: string
  label: string
  /** What this source is uniquely good at. */
  strength: string
}

export const NEWS_SOURCES: NewsSource[] = [
  { id: 'tavily', label: 'Tavily', strength: 'deep article extraction' },
  { id: 'groq', label: 'Groq Compound', strength: 'autonomous web research' },
  { id: 'openai', label: 'OpenAI Web', strength: 'reasoned search' },
  { id: 'perplexity', label: 'Perplexity', strength: 'real-time answers' },
  { id: 'xai-web', label: 'xAI Web', strength: 'broad coverage' },
  { id: 'xai-x', label: 'xAI X', strength: 'social pulse' },
]

/** The five sentiment buckets scored from the paper, with display hexes. */
export const SENTIMENT_BUCKETS = [
  { id: 'macro', label: 'macro', hex: '#6366f1' },
  { id: 'regulatory', label: 'regulatory', hex: '#a3a9cf' },
  { id: 'market', label: 'market', hex: '#22c55e' },
  { id: 'geopolitical', label: 'geopolitical', hex: '#f59e0b' },
  { id: 'social', label: 'social', hex: '#ef4444' },
] as const

/**
 * Future work, drawn dashed in the diagram — not shipped, and labeled so.
 */
export const COMPREHENSION_NOTE = {
  status: 'planned' as const,
  text: 'Each simulated participant reads the same paper at its own comprehension level — the FOMO trader skims the headline, the Methodical Investor reads the sourcing.',
}
