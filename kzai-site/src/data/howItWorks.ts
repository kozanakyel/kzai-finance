/**
 * Content for /how-it-works. Source of truth: the kzai-finance README
 * (people, the feed, the money, a day, the code) and the code it points to —
 * app/market/newspaper (the paper since 2026-11-09), app/people (a person,
 * their tools and written life) and app/society (the feed).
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
  { label: 'Store', plain: 'every row is appended; tomorrow starts from it', domain: 'day' },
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
  { title: 'Book', plain: 'the market maker · inventory · cash · fees', group: 'crowd' },
  { title: 'Flows', plain: 'net · gross · herding by heads and by capital', group: 'crowd' },
  { title: 'Ledger', plain: 'fills at the close · fee · money conserved', group: 'person' },
  { title: 'Limits', plain: 'max buy · max sell', group: 'person' },
  { title: 'Reflexes', plain: 'stop · target · band · DCA', group: 'person' },
  { title: 'Wallet', plain: 'cash · coins · entry · P&L', group: 'person' },
]

/** The day in five lines, for a reader who wants the shape before the detail. */
export const RECORD_STEPS = [
  ['Every morning, a real paper.', 'Real headlines, sorted into sections and printed before anyone decides.'],
  ['Thirty-eight people talk it over.', 'Early movers post first. Everyone else reads them and answers the same day.'],
  ['What they say is not what they do.', 'Every person reads the day and decides. The two are published side by side.'],
  ['Code does the maths.', 'Orders fill at the real close. Rules set weeks ago fire on their own.'],
  ['Every day is scored. Misses stay.', 'One run a day, appended, never rewritten. Each day is marked to the real close.'],
] as const

/** First questions about the simulation. */
export const QUESTIONS = [
  ['Is this a trading signal?', 'No. KZAI publishes what a simulated crowd did and how it scored. Its own record prints how often the crowd’s daily call was right, neutral days left out, beside the money against simply holding.'],
  ['Are the people real?', 'No. They are AI agents. Each one is written once, with a temperament, a wallet and limits of its own, and then lives day by day with a memory of what happened.'],
  ['Is the news real?', 'Yes. Each morning’s paper is built from real headlines of that day. Nobody sees tomorrow’s news, and a past day replays the paper stored on that day.'],
  ['Is the money real?', 'No. Wallets are simulated and orders fill at the real daily close, so the gains and losses follow the real price.'],
  ['Can I use the data?', 'Yes. An open MCP server at mcp.kzai.org/mcp lets your own agent read the record, no key needed, and a read-only API is there for your own code.'],
  ['Why Bitcoin, Ethereum and Starknet?', 'Bitcoin was the first arena. Ethereum and Starknet followed on 20 December 2026: the same 38 people trade each coin from a separate $10M wallet, and each crowd is scored on its own days.'],
] as const
