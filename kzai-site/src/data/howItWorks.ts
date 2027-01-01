/**
 * Content for /how-it-works: the method that stays when the coins, the days and
 * the number of people change. Those numbers live on /population, /record and
 * /research, not here. Source of truth is the code it describes: personas/ and
 * app/crowd/inputs.py (what a person is given), app/society (who reads whom),
 * research/society-exam (one thing changed, the same night asked again).
 */

type Figure = 'lives' | 'world' | 'trace' | 'twice' | 'answers'

export const STEPS: { figure: Figure; title: string; text: string; label: string }[] = [
  {
    figure: 'lives',
    title: 'We write lives',
    text: 'Each investor is given a past, memories, money and people to listen to. No two are alike.',
    label: 'Five people, each above a column of four layers: a past, memories, money and a circle. The layers differ in thickness from person to person.',
  },
  {
    figure: 'world',
    title: 'They share one real world',
    text: 'Everyone meets the same event. What they make of it is their own.',
    label: 'One falling price above five people who read it in five ways: it gets worse, it will pass, sell now, I can’t tell, it falls and I hold.',
  },
  {
    figure: 'trace',
    title: 'We follow the belief',
    text: 'Who held it first, who heard it from whom, who acted and who only watched. In a real market most of this stays hidden.',
    label: 'Seven people as lines through time. A belief forms in the first. Others read it: one believes and does nothing, one stays unconvinced, one hears it second hand and acts, and one never hears of it.',
  },
  {
    figure: 'twice',
    title: 'We live the moment again',
    text: 'The same people and the same news, with one thing changed. This is the experiment no real market allows.',
    label: 'The same group twice. On the left one person writes and eight read. On the right the writer is removed, and four of the readers choose differently.',
  },
  {
    figure: 'answers',
    title: 'We publish every answer',
    text: 'Some choices change by themselves. Only what goes beyond that counts, and a null result is a result.',
    label: 'Three results beside a band of what changes by itself: one lies beyond it and mattered, one lies inside it and did not, one reaches across the edge and is too early to say.',
  },
]

/** First questions about the simulation. */
export const QUESTIONS = [
  ['Is this a trading signal?', 'No. KZAI publishes what a simulated crowd did and how it scored. Its own record prints how often the crowd’s daily call was right, neutral days left out, beside the money against simply holding.'],
  ['Are the people real?', 'No. They are AI agents. Each one is written once, with a life, a wallet and limits of its own, and then lives day by day with a memory of what happened.'],
  ['Is the news real?', 'Yes. Each paper is built from real headlines of that day. Nobody sees tomorrow’s news, and a past day replays the paper stored on that day.'],
  ['Is the money real?', 'No. Wallets are simulated and orders fill at the real daily close, so the gains and losses follow the real price.'],
  ['Can I use the data?', 'Yes. An open MCP server at mcp.kzai.org/mcp lets your own agent read the record, no key needed, and a read-only API is there for your own code.'],
] as const
