export const SITE = {
  name: 'KZAI',
  wordmark: 'KZAI',
  slogan: 'From individual decisions to collective behaviour.',
  eyebrow: 'Agent-based research · First live arena: Bitcoin',
  tagline: 'An agent population simulation',
  thesis:
    'Different agents, each with its own memory, habits and wallet, read the same news and talk to each other. See what each one says, what each one does, and which patterns appear across the population, with the misses kept on record.',
  description:
    "KZAI runs a population of AI agents with their own memories and habits, lets them act on the day's news, and publishes what they did and how it scored.",
  origin: 'https://kzai.org',
  contactEmail: 'kozanakyel@gmail.com',
  /** The site's only compliance line, printed once in the footer. */
  disclaimer: 'KZAI publishes simulated research for information only. It is not investment advice.',
  /** Pinned under every analyst note, verbatim from the API's own line. */
  noteDisclaimer: 'Simulated analysis only. Not financial advice.',
  kirkeUrl: 'https://kirkeai.org',
} as const

export const NAV = [
  { to: '/how-it-works', label: 'How it works' },
  { to: '/#arenas', label: 'Arenas' },
  { to: '/today', label: 'Today' },
  { to: '/newspaper', label: 'Newspaper' },
  { to: '/record', label: 'Record' },
  { to: '/population', label: 'Population' },
  { to: '/research', label: 'Research' },
  { to: '/kirke', label: 'Kirke & MCP' },
] as const
