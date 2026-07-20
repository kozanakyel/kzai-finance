export const SITE = {
  name: 'KZAI Finance',
  wordmark: 'KZAI',
  tagline: 'Behavioral market simulation for digital assets',
  thesis: "We don't predict the market. We simulate the people in it.",
  contactEmail: 'kozanakyel@gmail.com',
  disclaimer: 'For informational purposes only. Not financial advice.',
} as const

export const NAV = [
  { to: '/', label: 'Overview' },
  { to: '/technology', label: 'Technology' },
  { to: '/science', label: 'Science' },
  { to: '/roadmap', label: 'Roadmap' },
] as const
