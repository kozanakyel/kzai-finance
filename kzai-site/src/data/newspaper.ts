/**
 * Content for the newspaper diagram on /technology. Source of truth:
 * juve/README.md "Newspaper routing" — six themes, one search route each
 * with a fallback, distilled into one daily paper that the crowd reads at
 * their own depth.
 */

export type NewsTheme = {
  id: string
  label: string
  /** The search tool that answers this theme's query. */
  source: string
  /** The route tried when the first one fails, if any. */
  fallback?: string
}

export const NEWS_THEMES: NewsTheme[] = [
  { id: 'macro_economic', label: 'Macro', source: 'Tavily news' },
  { id: 'regulatory_political', label: 'Regulatory & political', source: 'Groq Compound' },
  {
    id: 'market_analysis',
    label: 'Market analysis',
    source: 'Perplexity Agent API',
    fallback: 'OpenAI web search',
  },
  { id: 'geopolitical_global', label: 'Geopolitical', source: 'Perplexity Agent API' },
  { id: 'technical_trading', label: 'Technical', source: 'Groq Compound', fallback: 'Tavily news' },
  {
    id: 'social_pulse',
    label: 'Social pulse',
    source: 'Tavily over social domains',
    fallback: 'Perplexity Agent API',
  },
]

/** The five sentiment scores derived from the digest, with display hexes
    from the editorial ink-and-terracotta palette. */
export const SENTIMENT_SCORES = [
  { id: 'overall', label: 'overall', hex: '#4a4038' },
  { id: 'bitcoin', label: 'bitcoin', hex: '#23465a' },
  { id: 'trader', label: 'trader', hex: '#d9a27e' },
  { id: 'fed', label: 'fed', hex: '#c2552b' },
  { id: 'politics', label: 'politics', hex: '#6b5f53' },
] as const

/**
 * How the paper relates to the crowd: enrichment, never a dependency.
 */
export const DIGEST_NOTE =
  'The digest has six themes, and every one of them is allowed to be empty. A section is retried on its fallback route before it is allowed to be null; if it is still missing, the people who read it see a labeled empty page — never a fake one.'
