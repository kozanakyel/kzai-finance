export const SITE = {
  name: 'KZAI Finance',
  wordmark: 'KZAI',
  slogan: 'Watch the crowd.',
  tagline: 'A simulated crowd that trades on paper and publishes its score',
  thesis:
    "A crowd of investors with wallets, memories and opinions reads the day's paper, talks it over, and puts its money down. The verdict is what their money did, not what anyone said. We publish all of it: the orders, the words and the score.",
  subline:
    'A simulated crowd trades one market on paper every day, with money they carry forward and words they leave behind. We publish what they did and how it scored, denominators attached.',
  contactEmail: 'kozanakyel@gmail.com',
  disclaimer: 'For informational purposes only. Not financial advice.',
  /** Pinned under every analyst note, verbatim from the API's own line. */
  noteDisclaimer: 'Simulated analysis only. Not financial advice.',
  apiDocsUrl: 'https://api.kzai.org/docs',
} as const

export const NAV = [
  { to: '/', label: 'Overview' },
  { to: '/today', label: 'Today' },
  { to: '/record', label: 'Record' },
  { to: '/people', label: 'People' },
  { to: '/technology', label: 'Technology' },
  { to: '/history', label: 'History' },
] as const
