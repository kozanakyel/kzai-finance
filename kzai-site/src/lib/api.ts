/**
 * Types for the six read-only endpoints the site reads, mirroring the API's
 * OpenAPI schema (https://api.kzai.org/docs). Nullable there is nullable
 * here; the formatters render null as `n/a`.
 */

export type Verdict = 'bullish' | 'bearish' | 'neutral'
export type TrapSide = 'longs_exposed' | 'shorts_exposed' | 'none'
export type Action = 'BUY' | 'SELL' | 'HOLD'

export type Health = {
  status: string
  db_reachable: boolean
  symbol: string
  population: string
  newest_day: string | null
  n_days_stored: number
  schema_state: { code_head: string | null; db_revision: string | null; in_sync: boolean | null }
  version: string | null
  server_time: string
}

export type MarketMakerBook = {
  inventory_btc: number
  cash_usd: number
  equity_usd: number
  fee_income_usd: number
}

export type ForcedFlow = {
  shock_pct: number
  forced_sell_usd: number
  forced_buy_usd: number
  n_forced_sellers: number
  n_forced_buyers: number
}

export type Narrative = {
  model?: string
  crowd_read?: string
  market_maker_read?: string
  game_theory_read?: string
  what_changed?: string
  watch_tomorrow?: string[]
  disclaimer?: string
  is_fallback?: boolean
  fallback_reason?: string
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
  headcount_herding: number | null
  capital_herding: number | null
  crowd_implied_move_pct: number | null
  verdict: Verdict
  verdict_margin: number
  market_maker: MarketMakerBook
  forced_flows: ForcedFlow[]
  trap_side: TrapSide
  cost_usd: number
  warnings: string[]
  payload: {
    fee_bps?: number
    market?: MarketSnapshot
    sentiment?: SentimentScores
    narrative?: Narrative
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
  model: string
  action: Action
  trigger: string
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

export type CrowdDay = {
  run: CrowdRun
  n_runs_stored: number
  market: MarketSnapshot
  sentiment: SentimentScores
  narrative: Narrative
  has_note: boolean
  sections_present: string[]
  payoff_matrix: ForcedFlow[]
  people: PersonDay[]
}

export type CohortPnL = {
  archetype: string
  n_personas: number
  start_equity_usd: number
  end_equity_usd: number
  pnl_usd: number
  pnl_pct: number | null
  n_buys: number
  n_sells: number
  n_holds: number
  n_fallback: number
}

export type ModelBehaviour = {
  model: string
  n_decisions: number
  n_fallback: number
  action_shares: Record<string, number>
  mean_latency_s: number | null
  cost_usd: number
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
  crowd_start_equity_usd: number
  crowd_end_equity_usd: number
  buy_and_hold_pct: number | null
  crowd_pnl_pct: number | null
  mm_start_equity_usd: number
  mm_end_equity_usd: number
  mm_pnl_usd: number
  mm_fee_income_usd: number
  corr_activity_absret: number | null
  corr_flow_nextret: number | null
  corr_implied_real: number | null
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
  closes: (number | null)[]
}

export type CrowdRecord = {
  record: CrowdTrackRecord
  is_credible: boolean
  min_credible_sample: number
  equity: EquitySeries
}

export type ReadingDepth = 'full' | 'headlines'

export type Person = {
  code: string
  archetype: string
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
  initial_btc_fraction: number
  as_of: string | null
  cash_usd: number | null
  btc_units: number | null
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

export type Newspaper = {
  date: string
  generated_at: string
  digest: Record<string, string | null>
  sections_present: string[]
  sources_ok: number
  sources_total: number
  warnings: string[]
}

/** The six newspaper themes, in the order the paper prints them. */
export const NEWSPAPER_SECTIONS: { id: string; label: string }[] = [
  { id: 'macro_economic', label: 'Macro' },
  { id: 'regulatory_political', label: 'Regulatory & political' },
  { id: 'market_analysis', label: 'Market analysis' },
  { id: 'geopolitical_global', label: 'Geopolitical' },
  { id: 'technical_trading', label: 'Technical' },
  { id: 'social_pulse', label: 'Social pulse' },
]

export const SECTION_LABEL: Record<string, string> = Object.fromEntries(
  NEWSPAPER_SECTIONS.map((s) => [s.id, s.label]),
)

/** The five sentiment scores derived from the paper. */
export const SENTIMENT_KEYS: { id: string; label: string }[] = [
  { id: 'overall', label: 'overall' },
  { id: 'bitcoin', label: 'bitcoin' },
  { id: 'trader', label: 'trader' },
  { id: 'fed', label: 'fed' },
  { id: 'politics', label: 'politics' },
]

export const TRAP_LABEL: Record<TrapSide, string> = {
  longs_exposed: 'longs exposed',
  shorts_exposed: 'shorts exposed',
  none: 'none',
}

/** The hour the daily pipeline runs, stated once and never converted. */
export const PIPELINE_TIME = '18:07 Istanbul'
