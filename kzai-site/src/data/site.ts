export const SITE = {
  name: 'KZAI Finance',
  wordmark: 'KZAI',
  slogan: 'Watch the crowd.',
  tagline: 'A simulated crowd that trades on paper and publishes its score',
  thesis:
    "36 investors with wallets and memories read the day's paper, each places one order, and the market maker takes the other side. The verdict is arithmetic over their money. We publish what they did, what it cost them, and how it scored.",
  subline:
    '36 simulated investors trade one market on paper every day, with money they carry forward. We publish what they did and how it scored, denominators attached.',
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
