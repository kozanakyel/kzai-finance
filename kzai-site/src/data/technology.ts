/**
 * Content for the /technology page: the three layers of the crowd system,
 * the engineering rules that keep it honest, and the read-only API. Source
 * of truth: kzai-finance README and docs/plans/019-persona-agents.md
 * (2026-10-04) — the persona-agent crowd.
 */

export type TechLayer = {
  id: string
  phase: string
  title: string
  plain: string
  points: string[]
}

export const TECH_LAYERS: TechLayer[] = [
  {
    id: 'inputs',
    phase: 'Inputs',
    title: 'Prices, the paper, sentiment',
    plain:
      'Every day the system fetches the price window, writes itself a six-theme newspaper and derives five sentiment scores from it. The paper is the crowd’s information diet — and each person reads only their own pages of it.',
    points: [
      'Prices through a provider chain: Yahoo Finance, then Tiingo, then Twelve Data',
      'One query-generation call, six searches routed by theme, one distillation into six nullable sections',
      'Five sentiment scores over the digest — overall, asset, trader, fed, politics',
      'Forward-only and cache-first: a paper exists only for the day it was written',
      'Reading maps per person: full section, headline only, or nothing — plus a whale alert and, for social readers, retail chatter as counts',
    ],
  },
  {
    id: 'crowd',
    phase: 'The crowd',
    title: 'People who decide, a ledger that fills',
    plain:
      'Every person has a written home folder: a sub-type, reflex thresholds, a conviction-to-size table, an attention level, a tool budget, a social graph and a voice. Reflexes run in code before any model is called. The model is asked a question, not handed a checklist: what do you read in today, what will you do, and how sure are you? Arithmetic does the rest.',
    points: [
      'Wake: mark to market, then stops, take-profit targets, DCA and rebalancing fire in code; deposits land and are disclosed, never counted as flow',
      'Attention: each person looks with their own probability, higher on big moves or losses; the rest are stored asleep with no model call',
      'Round A: the early movers decide, post to the feed and DM; Round B: everyone else awake reads them the same day and replies',
      'A stacked prompt — common, archetype, sub-type, card, beliefs, voice — and up to four read-only tools: a section, a price history, their own ledger, the feed, a web search',
      'The answer names its evidence, a read of the day and a conviction; a validator checks every quote against the person’s pages and every number against their input, and an ungrounded answer becomes a flagged hold',
      'The ledger fills capped orders at the close with a fee; the computed market-maker book takes the other side; the payoff matrix asks what the crowd’s own stops would force at ±3% and ±5%',
      'Verdict by arithmetic — neutral unless net flow clears a margin of equity — with the belief balance and pent-up demand published beside it and never counted',
      'After the close the groups write tomorrow’s feed; on Sundays each person reflects on their own ledger and writes next week’s beliefs; every run stores whether the old rule table would have agreed',
    ],
  },
  {
    id: 'surfaces',
    phase: 'Surfaces',
    title: 'Append-only tables, a read-only API, this site',
    plain:
      'Append-only tables hold every run, every person-day, every message, every belief and every tool call. A read-only API serves them, this site reads it through a proxy, and a daily email carries the same note. Nothing on any surface can say more than the rows do.',
    points: [
      'crowd_runs and persona_days plus the messages, beliefs and tool-call tables: append-only, a day run twice has two rows',
      'The evaluator joins stored rows against real closes at $0 — cohort P&L net of deposits, book P&L, activity, verdict with n',
      'Nine GET endpoints, bearer-keyed, cached five minutes; every stat nullable; a population parameter keeps older crowds reachable',
      'This site reads those endpoints and nothing else — it never calls a model and never writes',
      'One result email per daily run, assembled from the same rows',
    ],
  },
]

export type EngineeringRule = {
  id: string
  term: string
  plain: string
  featured?: boolean
}

export const ENGINEERING_RULES: EngineeringRule[] = [
  {
    id: 'dependency-direction',
    term: 'Enforced dependency direction',
    plain:
      'Data flows one way: inputs → crowd → scoring. No layer can reach back and adjust the layer that feeds it — so results can never quietly influence their own inputs.',
  },
  {
    id: 'reflexes-first',
    term: 'Reflexes run before judgement',
    plain:
      'A stop, a target, a DCA schedule or a rebalancing band is the person’s own standing rule, so it fires in code before any model is called and is stored with its name. The model is never asked to pretend it noticed.',
  },
  {
    id: 'grounded',
    term: 'Every judgement is grounded or it is a hold',
    plain:
      'A decision must name its evidence: a sentence from the person’s own pages or a post, a number from a named input field. The validator checks each one; an answer it cannot place becomes a flagged hold, never a trade.',
    featured: true,
  },
  {
    id: 'no-vote',
    term: 'No language model votes on the verdict',
    plain:
      'The verdict is net flow against a margin, computed from filled orders. What the crowd believes is published beside it, marked as opinion, and is never counted. The analyst note is written afterwards from the numbers and may not contain a figure that is not in its input.',
    featured: true,
  },
  {
    id: 'ledger',
    term: 'Every order passes the ledger',
    plain:
      'A model returns an order, not a trade. The ledger caps it, fills it at the close, charges the fee and marks the wallet. Deposits are disclosed and never counted as flow or as gain. Money is conserved; a stored day replays at $0, and a replay never searches the web again.',
  },
  {
    id: 'audit',
    term: 'The old rules are kept as an audit',
    plain:
      'Before people decided by judgement, every stored decision could be reproduced by a 22-predicate rule table. That table still runs, silently, and each day records whether it would have given the same orders — so the move from rules to judgement is measured, not asserted.',
  },
]

export type ApiEndpoint = {
  path: string
  returns: string
  feeds: string
}

/** The nine endpoints this site reads, through the same-origin proxy. All take `?population=`. */
export const API_ENDPOINTS: ApiEndpoint[] = [
  {
    path: 'GET /health',
    returns: 'status and version only; it reads no database',
    feeds: 'the footer status line',
  },
  {
    path: 'GET /crowd/latest/{symbol}',
    returns: 'the newest run and a one-line verdict',
    feeds: 'the overview hero',
  },
  {
    path: 'GET /crowd/days/{symbol}/{date}',
    returns: 'a full day: run, market, sentiment, note, payoff matrix, belief line, rule check, messages, one row per person with evidence',
    feeds: 'the Today page and the hero square',
  },
  {
    path: 'GET /crowd/record/{symbol}',
    returns: 'the scored record by archetype and sub-type, credibility flag, equity series',
    feeds: 'the Record page',
  },
  {
    path: 'GET /crowd/people/{symbol}',
    returns: 'the people: traits, reading maps, reflexes, tools, social graph, beliefs, recent words, latest wallets',
    feeds: 'the People page',
  },
  {
    path: 'GET /crowd/messages/{symbol}/{date}',
    returns: 'the day’s posts, DMs and group messages by round',
    feeds: 'also carried on the day; kept for direct reads',
  },
  {
    path: 'GET /crowd/beliefs/{symbol}',
    returns: 'every person’s current beliefs, or a date range of them',
    feeds: 'People · beliefs',
  },
  {
    path: 'GET /crowd/tool-calls/{symbol}/{date}',
    returns: 'the read-only tool calls behind the day: tool, query, result count — never the result text',
    feeds: 'Today · a person’s tool calls',
  },
  {
    path: 'GET /newspaper/{symbol}/{date}',
    returns: 'the six-section digest and how many sources answered',
    feeds: 'Today · what they read',
  },
]
