/**
 * Content for /how-it-works: the crowd told as the design of an experiment.
 * Source of truth is the code it describes: kzai/deploy/crontab (the hours),
 * app/crowd/chain.py (the order of a day), app/crowd/inputs.py and
 * app/crowd/population.py (what a person is given and what is kept from them),
 * app/society (who reads whom), app/finance (the ledger and the verdict).
 * The only live numbers here are ONE_DAY, one stored day, dated.
 */

/** Who does a step: plain code, or a language or decision model. */
export type Who = 'code' | 'agent'

export const DESIGN = [
  { kind: 'The same for everyone', items: ['The closing price and market figures', 'The day’s paper', 'The instructions', 'The language model', 'The trading fee'] },
  { kind: 'Different for each', items: ['A written life', 'Cash and coins', 'Orders set in advance', 'Whom they follow', 'How often they look'] },
  { kind: 'Recorded every day', items: ['What they expect for tomorrow', 'What they order, and why', 'What they write to others', 'Who starts or stops following whom', 'What they hold after the close'] },
] as const

/** One day, in order. `when` is UTC. */
export const DAY_STEPS: { title: string; when?: string; who: Who; by: string; text: string }[] = [
  { title: 'Wake', when: '08:17 and 16:17', who: 'agent', by: 'decision model, then language model', text: 'A small model estimates how likely each person is to look at the market now, and a seeded draw decides. Those who look can write a note, a post or a message. Nobody trades.' },
  { title: 'Close', when: '00:00', who: 'code', by: 'code', text: 'The daily price closes. Every order of the day will fill at this price.' },
  { title: 'Paper', when: 'from 00:17', who: 'agent', by: 'editor and writers', text: 'The day’s real news is searched and written up once. Everyone who opens the paper reads the same text.' },
  { title: 'Orders set in advance', who: 'code', by: 'code', text: 'Stops, targets and regular purchases run first. A person whose order fires is not asked for a decision that night.' },
  { title: 'Who looks', who: 'code', by: 'code', text: 'A seeded draw again. A large move, a losing position or a long quiet spell raises the odds. Whoever does not look holds.' },
  { title: 'Early movers decide', who: 'agent', by: 'language model', text: 'Seven people are asked first. What they post and send can be read the same night.' },
  { title: 'The others decide', who: 'agent', by: 'language model', text: 'Each reads the people they follow, then answers alone: an expectation for tomorrow, an order or none, and the reason.' },
  { title: 'Ledger', who: 'code', by: 'code', text: 'Orders are capped by each person’s limits, filled at the close and charged 0.10%. The sum gives the day’s verdict.' },
  { title: 'Record', who: 'code', by: 'code', text: 'The day is stored and sealed. The evening’s group talk, the notebooks and the new follows are what tomorrow starts from.' },
]

export const KNOWS = [
  ['Their life', 'A written past and its facts: age, work, household, money, years in crypto.'],
  ['Their memory', 'The last 14 days of their notebook, their last eight weekly notes and every monthly note.'],
  ['Their money', 'Cash, coins, entry price, gain or loss, and the orders they have set.'],
  ['The market', 'The close, the change over one and seven days, a few standard indicators and five mood scores taken from the day’s news.'],
  ['The paper', 'Their own pages of it, on days they open it. A seeded draw decides that too.'],
  ['Other people', 'Posts by those they follow, messages from friends, and last evening’s group talk.'],
] as const

export const NOT_TOLD = [
  ['Their type', 'Cautious, panic, whale and the other labels are used to analyse the crowd. They never enter the prompt.'],
  ['The crowd’s verdict', 'They see what single people write, never the total.'],
  ['Their forecasting score', 'Whether earlier expectations came true is kept for whoever studies the crowd.'],
] as const

export const CHANNELS = [
  ['Post', 'People who follow the writer', 'The same night if it was written at a wake-up or by an early mover, otherwise the next day'],
  ['Direct message', 'One friend', 'The same'],
  ['Group talk', 'Members of the group', 'The next day'],
  ['Follow or unfollow', 'Changes whose posts arrive', 'From the next day. At most one of each a day, with a reason'],
] as const

/** 15 December 2026, Bitcoin, live. From /api/crowd/days/BTCUSDT/2026-12-15. */
export const ONE_DAY = {
  date: '15 December 2026',
  expected: [
    ['Down', 28],
    ['Unsure', 5],
    ['Not asked: an order had fired', 3],
    ['Did not look', 2],
  ],
  did: [
    { label: 'Held', n: 33, usd: null, by: 'none' },
    { label: 'Bought by decision', n: 1, usd: 3513, by: 'decision' },
    { label: 'Sold by decision', n: 1, usd: 695, by: 'decision' },
    { label: 'Sold by orders set in advance', n: 3, usd: 126859, by: 'order' },
  ],
  /** Net flow as a share of the crowd's equity, in percent. */
  flow: [
    { label: 'Decisions alone', pct: 0.04, verdict: 'neutral', by: 'decision' },
    { label: 'All orders', pct: -1.62, verdict: 'bearish', by: 'order' },
  ],
} as const

export const LIMITS = [
  ['How people behave.', 'The investors are AI agents. What they do may differ from what real investors do.'],
  ['Thirty-eight independent minds.', 'One language model answers for all of them, so they share its habits.'],
  ['An effect on real prices.', 'Orders fill against a simulated market maker and never reach a market.'],
  ['Skill from a short record.', 'The live record starts on 8 November 2026 and covers mostly a falling market, which rewards anyone holding cash.'],
  ['That their words are true.', 'Nobody corrects what a person writes. They can misquote the paper or invent a reason, and it is stored as they said it.'],
  ['One fixed answer.', 'The draws repeat exactly. A new call to the language model can answer differently.'],
] as const

export const PAPER_SECTIONS = [
  ['Shared by every coin', 'Front page, macro, politics and regulation, geopolitics, markets'],
  ['Written for each coin', 'Coin news, flows and on-chain, technical, social pulse'],
  ['Who reads what', 'Each person has their own pages: some in full, some by headline, some not at all'],
  ['What is never done', 'A paper is not written later for a past day, because that would be hindsight. A section that could not be written stays empty.'],
] as const

/** First questions about the simulation. */
export const QUESTIONS = [
  ['Is this a trading signal?', 'No. KZAI publishes what a simulated crowd did and how it scored. Its own record prints how often the crowd’s daily call was right, neutral days left out, beside the money against simply holding.'],
  ['Are the people real?', 'No. They are AI agents. Each one is written once, with a life, a wallet and limits of its own, and then lives day by day with a memory of what happened.'],
  ['Is the news real?', 'Yes. Each paper is built from real headlines of that day. Nobody sees tomorrow’s news, and a past day replays the paper stored on that day.'],
  ['Is the money real?', 'No. Wallets are simulated and orders fill at the real daily close, so the gains and losses follow the real price.'],
  ['Can I use the data?', 'Yes. An open MCP server at mcp.kzai.org/mcp lets your own agent read the record, no key needed, and a read-only API is there for your own code.'],
  ['Why Bitcoin, Ethereum and Starknet?', 'Bitcoin was the first arena. Ethereum and Starknet followed on 19 December 2026: the same 38 people trade each coin from a separate $10M wallet, and each crowd is scored on its own days.'],
] as const
