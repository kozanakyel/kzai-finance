/**
 * Types for the nine read-only endpoints the site reads, mirroring the API's
 * OpenAPI schema (https://api.kzai.org/docs). Nullable there is nullable
 * here; the formatters render null as `n/a`.
 *
 * Three populations share these shapes. `crowd-v1` is the
 * checklist crowd: its rows carry the plan 019 keys as null or empty, and
 * the pages render that as "no judgement", never as zero. `crowd-v2` (plan
 * 019) is the persona-agent crowd: reflexes, attention, two rounds, tools,
 * messages, beliefs. `crowd-v3` (since 2026-11-09) is the same shape with
 * written lives, two wake-ups a day, follows and memory.
 */

export type Verdict = 'bullish' | 'bearish' | 'neutral'
export type Action = 'BUY' | 'SELL' | 'HOLD'

/** Where a person's order came from. `decision` is a model judgement;
 *  `reflex` and `schedule` ran in code before any model call; `asleep` is
 *  a stored HOLD for someone who did not look today. */
export type OrderSource = 'decision' | 'reflex' | 'schedule' | 'asleep'
/** A: the six early movers who post first. B: everyone else awake. */
export type Round = 'A' | 'B'
export type Read = 'bullish' | 'bearish' | 'unclear'
/** Light / normal / heavy map to the person's own size table. */
export type Conviction = 'light' | 'normal' | 'heavy'
export type MessageRound = 'A' | 'B' | 'evening'
export type MessageKind = 'post' | 'dm' | 'group'

/** One line someone wrote today: a post to the feed, a DM to a person
 *  (`to` is their code), or a group message (`to` is the group name). */
export type Message = {
  date: string
  round: MessageRound
  from: string
  kind: MessageKind
  to: string | null
  /** At most 280 characters. */
  text: string
  /** Did the validator accept what it quotes? */
  grounded: boolean
}

/** A weekly belief, written by the Sunday reflect call from the person's
 *  own ledger facts. Enters their prompt from the following Monday. */
export type Belief = {
  code: string
  date: string
  text: string
  from_fact: string | null
  note: string | null
}

/** A read-only tool call behind a decision. The result text is not served. */
export type ToolCall = {
  code: string
  tool: string
  arguments: Record<string, unknown>
  ok: boolean
  n_results: number | null
  n_dropped_after_close: number | null
  called_at: string | null
  cost_usd: number | null
}

/** One piece of grounding: a sentence quoted from the person's pages or a
 *  post, and/or a number from a named input field. Either may be null. */
export type Evidence = {
  source: string | null
  quote: string | null
  value: number | null
}

/** A reflex the person set for themselves: a stop or a take-profit target. */
export type StandingOrder = {
  kind: 'stop' | 'target'
  pct: number
  sell_pct: number
}

/** Liveness only: the API process answers. It reads no database. */
export type Health = {
  status: string
  version: string | null
  server_time: string
}

export type MarketMakerBook = {
  inventory_units: number
  cash_usd: number
  equity_usd: number
  fee_income_usd: number
}

export type MarketSnapshot = {
  date?: string
  close?: number
  rsi?: number | null
  vol_regime?: string
  volatility?: number | null
  price_change_24h_pct?: number | null
  price_change_7d_pct?: number | null
}

export type SentimentScores = Record<string, number | null>

export type CrowdRun = {
  run_id?: string
  population_id: string
  symbol: string
  simulation_date: string
  generated_at?: string
  mode: string
  close: number
  n_personas: number
  n_called: number
  n_fallback: number
  buy_usd: number
  sell_usd: number
  net_flow_usd: number
  gross_flow_usd: number
  crowd_equity_usd: number
  flow_ratio: number
  activity_ratio: number
  heads_buy: number
  heads_sell: number
  heads_hold: number
  /** People who did not look today; stored as HOLD. A subset of heads_hold. */
  heads_asleep: number
  /** Orders placed by code — stops, targets, DCA, rebalancing — before any model call. */
  n_reflex_orders: number
  /** Scheduled deposits today. Disclosed, never counted as flow. */
  deposits_usd: number
  headcount_herding: number | null
  capital_herding: number | null
  verdict: Verdict
  verdict_margin: number
  /** What people believe, −1…+1, shown beside the verdict and never counted as money. */
  belief_balance: number | null
  /** What people without cash or coins would do if they could. Opinion, not flow. */
  pent_up_buy_usd: number | null
  pent_up_sell_usd: number | null
  market_maker: MarketMakerBook
  cost_usd: number
  warnings: string[]
  payload: {
    fee_bps?: number
    market?: MarketSnapshot
    sentiment?: SentimentScores
    newspaper_sections_present?: string[]
    [key: string]: unknown
  }
}

export type CrowdLatest = {
  run: CrowdRun
  verdict_line: string
  n_days_stored: number
}

export type PersonDay = {
  code: string
  archetype: string
  subtype?: string | null
  model: string
  action: Action
  /** `judgement` for a model decision, a reflex or schedule name for a code order, `none` when asleep. */
  trigger: string
  order_source: OrderSource
  deposit_usd: number
  round: Round | null
  asleep: boolean
  /** `018` checklist, `019` judgement, `020` judgement since 2026-12-23 . */
  prompt_version: string
  read: Read | null
  read_note: string | null
  /** What they expect for tomorrow. Before `020` an empty answer was stored as `unsure`. */
  outlook_tomorrow?: 'up' | 'down' | 'flat' | 'unsure' | 'not_my_horizon' | null
  conviction: Conviction | null
  evidence: Evidence[]
  grounding_ok: boolean | null
  n_tool_calls: number
  standing_orders: StandingOrder[]
  order_usd: number
  requested_pct: number
  executed_pct: number
  capped: boolean
  confidence: number | null
  equity_usd: number
  pnl_pct: number | null
  realized_pnl_usd: number | null
  drawdown_pct: number | null
  mood: string
  fallback: boolean
  fallback_reason: string
  journal: string
  cost_usd: number | null
  latency_s: number | null
}

/** The filled orders of one origin, as a share of the day's equity too. */
export type FlowPart = {
  n_buys: number
  n_sells: number
  buy_usd: number
  sell_usd: number
  net_usd: number
  flow_ratio: number
}

/** The day's flow in two parts: what people decided and what a rule placed for
 *  them. Recomputed from the stored orders; `run.verdict` stays the verdict. */
export type FlowSplit = {
  own: FlowPart
  automatic: FlowPart
  /** The automatic part by rule (`stop_loss`, `dca`, ...), largest net first. */
  rules: (FlowPart & { rule: string })[]
  verdict: Verdict
  own_verdict: Verdict
  automatic_changed_verdict: boolean
}

export type CrowdDay = {
  run: CrowdRun
  n_runs_stored: number
  market: MarketSnapshot
  sentiment: SentimentScores
  sections_present: string[]
  people: PersonDay[]
  /** One line on what the crowd believes. Null for a checklist population. */
  belief_line: string | null
  /** The same rows as /crowd/messages/{date}. */
  messages: Message[]
  /** Null for the checklist crowd, whose rows do not say who placed an order. */
  flow_split?: FlowSplit | null
}

export type CohortPnL = {
  archetype: string
  /** Set on `subtype_cohorts` rows, null on archetype rows. */
  subtype: string | null
  n_personas: number
  start_equity_usd: number
  end_equity_usd: number
  /** Deposits over the window; P&L is net of them. */
  deposits_usd: number
  pnl_usd: number
  pnl_pct: number | null
  n_buys: number
  n_sells: number
  n_holds: number
  n_fallback: number
  n_reflex_orders: number
  /** Person-days spent asleep. */
  n_asleep: number
}

export type ModelBehaviour = {
  model: string
  n_decisions: number
  n_fallback: number
  action_shares: Record<string, number>
  mean_latency_s: number | null
  cost_usd: number
}

/** The crowd's money beside a passive wallet: same start, same deposits, no fees, always
 *  the crowd's average share in the coin. Hindsight, since that average is only known
 *  afterwards. `scope` is the whole window, or one mode when the record has both. */
export type ExposureMatch = {
  scope: 'all' | 'live' | 'replay'
  first_day: string
  last_day: string
  n_moves: number
  /** 0 to 1 */
  avg_asset_share: number
  start_equity_usd: number
  deposits_usd: number
  crowd_pnl_pct: number
  matched_pnl_pct: number
}

export type CrowdTrackRecord = {
  population_id: string
  symbol: string
  n_runs: number
  n_days_scored: number
  first_day: string | null
  last_day: string | null
  mode_counts: Record<string, number>
  cohorts: CohortPnL[]
  subtype_cohorts: CohortPnL[]
  /** Person-days asleep over the window. */
  n_asleep: number
  crowd_start_equity_usd: number
  crowd_end_equity_usd: number
  /** New cash deposited over the window; crowd P&L is net of it. */
  crowd_deposits_usd: number
  buy_and_hold_pct: number | null
  crowd_pnl_pct: number | null
  /** Absent on an API older than the field. */
  exposure?: ExposureMatch[]
  mm_start_equity_usd: number
  mm_end_equity_usd: number
  mm_pnl_usd: number
  mm_fee_income_usd: number
  corr_activity_absret: number | null
  corr_flow_nextret: number | null
  n_corr: number
  verdict_hit_rate: number | null
  verdict_n: number
  verdict_spread: Record<string, number>
  neutral_baseline: number | null
  models: ModelBehaviour[]
  total_cost_usd: number
}

export type EquitySeries = {
  dates: string[]
  crowd_equity: number[]
  buy_and_hold_equity: number[]
  mm_equity: number[]
  mm_fee_income: number[]
  flow_ratios?: number[]
  closes: (number | null)[]
}

export type CrowdRecord = {
  record: CrowdTrackRecord
  is_credible: boolean
  min_credible_sample: number
  equity: EquitySeries
}

export type ReadingDepth = 'full' | 'headlines'

/** A tool a person may call, with its budget: a bare integer is calls per
 *  day (0 = not allowed), an object carries `per_day` and sometimes `topic`
 *  (web_search). */
export type ToolSpec = number | { per_day?: number; topic?: string; [key: string]: unknown } | boolean | null

/** A reflex threshold: a plain number (`stop_loss_pct: 7.7`) or a small
 *  object for a schedule or a band (`dca: {weekday, pct_cash}`,
 *  `rebalance: {band, target_asset_weight}`). */
export type ReflexSpec = number | Record<string, number | string | null> | null

/** A belief as it rides on a person: no code, since it is theirs. */
export type PersonBelief = { text: string; from_fact: string | null; date: string }

/** The last few things a person wrote, as served on their row. */
export type PersonMessage = Omit<Message, 'from' | 'grounded'>

export type Person = {
  code: string
  archetype: string
  /** One of the 21 sub-types; null on a checklist population. */
  subtype: string | null
  round: Round | null
  follows: string[] | null
  /** code → one-line note on the friendship. */
  friends: Record<string, string> | null
  groups: string[] | null
  tools: Record<string, ToolSpec> | null
  /** e.g. stop_loss_pct, stop_sell_pct, take_profit_pct, take_profit_sell_pct, dca, rebalance */
  reflexes: Record<string, ReflexSpec> | null
  beliefs: PersonBelief[] | null
  beliefs_as_of: string | null
  /** The last 6 in 7 days. */
  recent_messages: PersonMessage[] | null
  deposits_total_usd: number | null
  model: string
  reasoning_effort: string | null
  backstory: string
  loss_tolerance_pct: number
  patience_days: number
  leverage: number
  reads: Record<string, ReadingDepth>
  sees_whale_alert: boolean
  sees_retail_chatter: boolean
  initial_cash_usd: number
  initial_asset_fraction: number
  as_of: string | null
  cash_usd: number | null
  units: number | null
  equity_usd: number | null
  pnl_pct: number | null
  realized_pnl_usd: number | null
  mood: string | null
  last_actions: Action[]
  last_journal: string | null
  days_in_position: number | null
}

export type People = {
  population: string
  symbol: string
  as_of: string | null
  people: Person[]
}

export type Messages = {
  population: string
  symbol: string
  date: string
  messages: Message[]
}

export type Beliefs = {
  population: string
  symbol: string
  start: string | null
  end: string | null
  beliefs: Belief[]
}

export type ToolCalls = {
  population: string
  symbol: string
  date: string
  tool_calls: ToolCall[]
}

/** A stored headline for one section, written after the paper was frozen,
 *  from that section's text only; the people never see it. */
export type SectionHeadline = { headline: string; deck: string | null }

export type Newspaper = {
  date: string
  generated_at: string
  digest: Record<string, string | null>
  sections_present: string[]
  sources_ok: number
  sources_total: number
  warnings: string[]
  /** Null for papers stored before headlines existed; a section is null when
   *  its headline failed the check against the text or the section was empty. */
  headlines?: Record<string, SectionHeadline | null> | null
}

/** Which part of the paper a section belongs to. Since 2026-11-09 a day's paper is a
 *  global edition made once a day for every coin, plus the coin's own desk. Papers
 *  stored before that have only the six old sections; they keep their old order. */
export type PaperEdition = 'global' | 'desk'

/** The first day of the paper as a global edition with a front page. Days
 *  before it had short wire briefings instead; /newspaper keeps them, in
 *  their own format, and numbers The Morning Paper from this day. */
export const MORNING_PAPER_SINCE = '2026-11-09'

/** Every section a paper can carry, in the order the paper prints them. */
export const NEWSPAPER_SECTIONS: { id: string; label: string; edition: PaperEdition }[] = [
  { id: 'front_page', label: 'Front page', edition: 'global' },
  { id: 'macro_economic', label: 'Macro', edition: 'global' },
  { id: 'regulatory_political', label: 'Politics & regulation', edition: 'global' },
  { id: 'geopolitical_global', label: 'Geopolitics', edition: 'global' },
  { id: 'markets', label: 'Markets', edition: 'global' },
  { id: 'coin_news', label: 'Coin news', edition: 'desk' },
  { id: 'market_analysis', label: 'Flows & on-chain', edition: 'desk' },
  { id: 'technical_trading', label: 'Technical', edition: 'desk' },
  { id: 'social_pulse', label: 'Social pulse', edition: 'desk' },
]

export const PAPER_EDITION_LABEL: Record<PaperEdition, string> = {
  global: 'Global edition · every coin',
  desk: 'The coin desk',
}

/** The sections a stored paper actually has, in print order; a key the site does not
 *  know yet is shown last under its own id rather than hidden. */
/** One row of the tamper-evidence chain (GET /anchors/{symbol}). A day's root is
 *  timestamped on Bitcoin through OpenTimestamps; the first row may be a genesis row
 *  covering every day stored before sealing began. */
export type Anchor = {
  day: string
  public_hash: string
  full_hash: string
  prev_root: string
  root: string
  manifest: Record<string, unknown>
  ots_status: string
  bitcoin_height: number | null
  bitcoin_time?: string | null
  created_at: string
  note: string | null
}

export type Anchors = { population: string; symbol: string; anchors: Anchor[] }

export function paperSections(digest: Record<string, string | null>) {
  const known = NEWSPAPER_SECTIONS.filter((s) => s.id in digest)
  const extra = Object.keys(digest)
    .filter((k) => !NEWSPAPER_SECTIONS.some((s) => s.id === k))
    .map((k) => ({ id: k, label: k.replace(/_/g, ' '), edition: 'desk' as PaperEdition }))
  return [...known, ...extra]
}

export const SECTION_LABEL: Record<string, string> = Object.fromEntries(
  NEWSPAPER_SECTIONS.map((s) => [s.id, s.label]),
)

/** The five sentiment scores derived from the paper. */
export const SENTIMENT_KEYS: { id: string; label: string }[] = [
  { id: 'overall', label: 'overall' },
  { id: 'asset', label: 'asset' },
  { id: 'trader', label: 'trader' },
  { id: 'fed', label: 'fed' },
  { id: 'politics', label: 'politics' },
]

/** The coin this site shows. The API holds others; the public site is Bitcoin. */
export const SYMBOL = 'BTCUSDT'

/** When a day is published: after its daily bar closes. */
export const PIPELINE_TIME = '00:00 UTC close'
export const PIPELINE_NOTE = `Each run is published after the ${PIPELINE_TIME}, for the day that just ended.`

export const ORDER_SOURCE_LABEL: Record<OrderSource, string> = {
  decision: 'judgement',
  reflex: 'reflex',
  schedule: 'schedule',
  asleep: 'asleep',
}

export const MESSAGE_ROUND_LABEL: Record<MessageRound, string> = {
  A: 'round A · early movers',
  B: 'round B · everyone awake',
  evening: 'evening · groups',
}

/** `/crowd/scorecard/{symbol}`: every stored crowd, oldest first, scored the
 *  way a reader asks it — when the crowd picked a side, did the next close go
 *  that way (by sign, no band). Neutral days are not calls. */
export type ScoredDay = {
  date: string
  verdict: Verdict
  /** What the people's own decisions alone read that day. A note: the call that is scored is `verdict`. */
  own_verdict?: Verdict | null
  mode: string
  day_move_pct: number | null
  next_move_pct: number
  hit: boolean | null
}

export type CrowdScorecard = {
  population_id: string
  symbol: string
  first_day: string | null
  last_day: string | null
  days_scored: number
  mode_counts: Record<string, number>
  calls: Record<string, number>
  directional: {
    n: number
    hits: number
    bullish: { n: number; hits: number }
    bearish: { n: number; hits: number }
    followed_the_day: number
    against_the_day: number
    against_the_day_hits: number
    avg_move_when_right_pct: number | null
    avg_move_when_wrong_pct: number | null
  }
  neutral: { n: number; flat: number; band_pct: number }
  money: { crowd_pnl_pct: number | null; hold_pct: number | null; mm_pnl_usd: number | null }
  days: ScoredDay[]
}

export type Scorecard = {
  symbol: string
  live_population: string
  crowds: CrowdScorecard[]
}
