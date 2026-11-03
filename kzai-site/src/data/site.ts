export const SITE = {
  name: 'KZAI',
  wordmark: 'KZAI',
  slogan: 'Put any question to a crowd.',
  eyebrow: 'Agent population simulation · First arena: Bitcoin',
  tagline: 'An agent population simulation',
  thesis:
    'KZAI runs a population of AI agents, each with a life, a memory and habits of their own. Every day they read the news, decide and act. We publish what they did and score it in public.',
  description:
    "KZAI runs a population of AI agents with their own memories and habits, lets them act on the day's news, and publishes what they did and how it scored.",
  origin: 'https://kzai.org',
  contactEmail: 'kozanakyel@gmail.com',
  /** The site's only compliance line, printed once in the footer. */
  disclaimer: 'KZAI publishes simulated research for information only. It is not investment advice.',
  /** Pinned under every analyst note, verbatim from the API's own line. */
  noteDisclaimer: 'Simulated analysis only. Not financial advice.',
  apiDocsUrl: 'https://api.kzai.org/docs',
  kirkeUrl: 'https://kirkeai.org',
} as const

export const NAV = [
  { to: '/how-it-works', label: 'How it works' },
  { to: '/#arenas', label: 'Arenas' },
  { to: '/today', label: 'Today' },
  { to: '/record', label: 'Record' },
  { to: '/population', label: 'Population' },
  { to: '/research', label: 'Research' },
  { to: '/kirke', label: 'Kirke & MCP' },
] as const
