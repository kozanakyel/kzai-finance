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

/** The five sentiment buckets scored from the paper, with display hexes
    from the editorial ink-and-terracotta palette. */
export const SENTIMENT_BUCKETS = [
  { id: 'macro', label: 'macro', hex: '#57554c' },
  { id: 'regulatory', label: 'regulatory', hex: '#8a887f' },
  { id: 'market', label: 'market', hex: '#4a7c47' },
  { id: 'geopolitical', label: 'geopolitical', hex: '#c2764f' },
  { id: 'social', label: 'social', hex: '#a4462b' },
] as const

/**
 * Shipped 2026-08-01 (juve plan 014) — drawn solid in the diagram. Each
 * personality archetype is wired to its own slice of the daily paper.
 */
export const COMPREHENSION_NOTE = {
  status: 'shipped' as const,
  text: 'Each archetype reads only its own sections of the paper — the FOMO trader gets the social and market pulse, the Methodical Investor gets the macro and regulatory sourcing — while the scenario, market-maker and game-theory layers read the full six-theme digest.',
}

/**
 * How the paper relates to the pipeline: enrichment, never a dependency.
 */
export const DIGEST_NOTE =
  'The digest has six themes, and every one of them is allowed to be empty. The paper is cache-first and never a hard dependency: if it is missing, the agents see a labeled context warning — never a fake input.'
