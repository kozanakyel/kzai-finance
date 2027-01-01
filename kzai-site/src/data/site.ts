export const SITE = {
  name: 'KZAI',
  wordmark: 'KZAI',
  slogan: 'From individual decisions to collective behaviour.',
  /** The one question the lab studies; the home page and the footer print it. */
  question: 'How do AI agents form beliefs, make decisions and influence one another under uncertainty?',
  description:
    'KZAI is a research lab that simulates a society of AI investors to study how agents form beliefs, make decisions and influence one another under uncertainty.',
  origin: 'https://kzai.org',
  contactEmail: 'hello@kzai.org',
  /** The site's only compliance line, printed once in the footer. */
  disclaimer: 'KZAI publishes simulated research for information only. It is not investment advice.',
  kirkeUrl: 'https://kirkeai.org',
} as const

export const NAV = [
  { to: '/how-it-works', label: 'How it works' },
  { to: '/today', label: 'Today' },
  { to: '/newspaper', label: 'Newspaper' },
  { to: '/record', label: 'Record' },
  { to: '/population', label: 'Population' },
  { to: '/research', label: 'Research' },
  { to: '/kirke', label: 'Kirke & MCP' },
] as const
