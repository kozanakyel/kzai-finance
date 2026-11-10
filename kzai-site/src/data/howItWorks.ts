/**
 * Content for /how-it-works. Source of truth: the kzai-finance README
 * (people, the feed, the money, a day, the code) and the code it points to —
 * app/market/newspaper (the paper since 2026-11-09), app/people (a person,
 * their tools and written life) and app/society (the feed and its memory).
 * Prose only: no live number lives here.
 */

/** The four colours of the day ring and the worlds diagram. */
export type Domain = 'market' | 'money' | 'society' | 'people' | 'day'

export const DOMAIN_HEX: Record<Domain, string> = {
  market: '#23465a',
  money: '#6e7238',
  society: '#d9a27e',
  people: '#c2552b',
  day: '#e8a93b',
}

export const DOMAIN_LABEL: Record<Domain, string> = {
  market: 'market',
  money: 'money',
  society: 'society',
  people: 'people',
  day: 'the day',
}

/** One day, in order, clockwise from the top of the ring. */
export const DAY_STEPS: { label: string; plain: string; domain: Domain }[] = [
  { label: 'Prices', plain: 'the daily bar for the coin, after its close', domain: 'market' },
  { label: 'Newspaper', plain: 'the global edition and the coin’s desk', domain: 'market' },
  { label: 'Sentiment', plain: 'five scores read from the paper', domain: 'market' },
  { label: 'Mark wallets', plain: 'every wallet marked at the close', domain: 'money' },
  { label: 'Reflexes', plain: 'stops, targets, DCA and bands fire in code, before any model', domain: 'money' },
  { label: 'Who looks', plain: 'each person looks with their own odds; the rest sleep, with no model call', domain: 'society' },
  { label: 'Round A', plain: 'the early movers read, post and message', domain: 'people' },
  { label: 'Round B', plain: 'everyone else awake reads them and decides alone', domain: 'people' },
  { label: 'Ledger', plain: 'orders fill at the real close, capped, with a fee', domain: 'money' },
  { label: 'Book · verdict', plain: 'the market maker takes the other side; the verdict is arithmetic', domain: 'money' },
  { label: 'Evening talk', plain: 'groups write tomorrow’s feed; words move no money', domain: 'society' },
  { label: 'Note · store', plain: 'the analyst explains and never votes; every row is appended', domain: 'day' },
]

/** The six prompt layers of a person, outside in. */
export const PERSON_LAYERS = ['Shared rules', 'Archetype · 6 kinds', 'Sub-type · 21 kinds', 'My card', 'My beliefs', 'My voice'] as const

export const PERSON_HOLDS: { title: string; plain: string; domain: Domain }[] = [
  { title: 'Wallet', plain: 'cash · coins · entry · P&L', domain: 'money' },
  { title: 'Reflexes', plain: 'stop · target · DCA · rebalancing band', domain: 'money' },
  { title: 'Tools', plain: 'read a section · price history · my history · my feed · web search · notebook', domain: 'market' },
  { title: 'Memory', plain: 'my trades and my beliefs, written from my own ledger', domain: 'society' },
]

export const WRITTEN_LIFE = [
  {
    file: 'story.md',
    plain:
      'Their life in their own words: where they come from, what money means to them, how they have traded year by year, and how they break their own rules.',
  },
  {
    file: 'life.yaml',
    plain:
      'The facts: age, work, household, money pressures, their crypto history by year, what they read and watch, how they are online.',
  },
] as const

export const FEED_KINDS = [
  { id: 'post', title: 'Post', plain: 'reaches who follows you, the same day' },
  { id: 'dm', title: 'Direct message', plain: 'reaches one friend' },
  { id: 'group', title: 'Group', plain: 'in the evening, words only' },
  { id: 'money', title: 'No money here', plain: 'words change no wallet' },
] as const

/** The paper since 2026-11-09 (app/market/newspaper). */
export const PAPER_LANES = [
  {
    id: 'global',
    title: 'Global edition',
    when: 'once a day · every coin',
    tone: 'sea',
    steps: [
      { title: 'Two discovery searches', plain: 'whole articles, to see what the day brought' },
      { title: 'Global editor', plain: 'writes five searches, each naming the day’s biggest story' },
      { title: 'Searches through Treg', plain: 'Tavily · TinyFish · Keenable · Exa · Perplexity' },
      { title: 'Five section writers', plain: 'one call each, no length limit, every source named' },
    ],
    sections: ['Front page', 'Macro', 'Politics & regulation', 'Geopolitics', 'Markets'],
  },
  {
    id: 'desk',
    title: 'Coin desk',
    when: 'when the coin is first asked that day',
    tone: 'signature',
    steps: [
      { title: 'Desk editor', plain: 'reads the written front page and markets' },
      { title: 'Four searches + X', plain: 'X through TikHub or AnyAPI' },
      { title: 'Four section writers', plain: 'one call each, from that section’s searches only' },
    ],
    sections: ['Coin news', 'Flows & on-chain', 'Technical', 'Social pulse'],
  },
] as const

export const PAPER_READERS = [
  { title: 'One paper per reader', plain: 'the global sections first, then the desk' },
  { title: 'Reading maps', plain: 'each person: in full · headlines only · not at all' },
  { title: 'Five sentiment scores', plain: 'overall · asset · trader · fed · politics' },
] as const

export const PAPER_RULES = [
  'At most 15 searches for one coin’s paper; a second coin the same day adds only its desk.',
  'No Claude or Anthropic web search.',
  'A paper is written only for the day that just closed. A paper researched today about a past day is hindsight, so it is never backfilled.',
  'A section that could not be written stays empty and labelled, never invented.',
] as const

/** The money, top down: the crowd's three layers, then each person's four. */
export const MONEY_LAYERS: { title: string; plain: string; group: 'crowd' | 'person' }[] = [
  { title: 'Verdict', plain: 'neutral unless net flow passes the margin of equity', group: 'crowd' },
  { title: 'Book · payoff', plain: 'the market maker · who is forced at a ±3% or ±5% shock', group: 'crowd' },
  { title: 'Flows', plain: 'net · gross · herding by heads and by capital', group: 'crowd' },
  { title: 'Ledger', plain: 'fills at the close · fee · money conserved', group: 'person' },
  { title: 'Limits', plain: 'max buy · max sell', group: 'person' },
  { title: 'Reflexes', plain: 'stop · target · band · DCA', group: 'person' },
  { title: 'Wallet', plain: 'cash · coins · entry · P&L', group: 'person' },
]

/** app/ in the backend, top down: imports only go down. */
export const CODE_LAYERS: { name: string; plain: string; side?: boolean }[] = [
  { name: 'app/api · scripts', plain: 'endpoints, commands, the daily cron' },
  { name: 'app/crowd', plain: 'one day: joins everything' },
  { name: 'app/society', plain: 'ties · feed · rounds · memory' },
  { name: 'app/people', plain: 'agent · prompts · tools · memory · lives' },
  { name: 'app/finance', plain: 'wallet · ledger · verdict', side: true },
  { name: 'app/market', plain: 'coins · prices · paper', side: true },
  { name: 'app/infra', plain: 'db · llm · prices · mail · services' },
]
