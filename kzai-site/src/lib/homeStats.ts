import { project, type Brief } from './brief.ts'
import type { CrowdLatest, CrowdRecord } from './api'
import { pctSigned } from './format.ts'

export type HomeStats = {
  brief?: Brief
  date: string
  sold: number
  bought: number
  held: number
  days: number
  crowd: number | null
  hold: number | null
}

export type Snapshots = Partial<Record<string, HomeStats>>

type Trades = Pick<HomeStats, 'date' | 'sold' | 'bought' | 'held'>
type Returns = Pick<HomeStats, 'date' | 'days' | 'crowd' | 'hold'>

function validDate(date: unknown): date is string {
  return typeof date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(date)
    && Number.isFinite(Date.parse(date)) && new Date(date).toISOString().slice(0, 10) === date
}

function validTrades(t: Trades) {
  return validDate(t.date) && [t.sold, t.bought, t.held].every(n => Number.isSafeInteger(n) && n >= 0)
}

function validReturns(r: Returns) {
  return validDate(r.date) && Number.isSafeInteger(r.days) && r.days >= 0
    && [r.crowd, r.hold].every(n => n === null || Number.isFinite(n))
}

// Project explicitly at both trust boundaries. Never put an API body into HTML.
export function checked(value?: HomeStats): HomeStats | undefined {
  if (!value || !validTrades(value) || !validReturns(value)) return
  const { date, sold, bought, held, days, crowd, hold } = value
  const brief = value.brief?.run && project(value.brief.run.symbol, date, value.brief)
  return { date, sold, bought, held, days, crowd, hold, ...(brief ? {brief} : {}) }
}

function tradesFor(symbol: string, latest?: CrowdLatest) {
  const run = latest?.run
  if (!run || run.symbol !== symbol || !run.population_id || run.mode !== 'live'
    || !Number.isSafeInteger(run.n_personas) || run.n_personas <= 0
    || !Number.isSafeInteger(run.heads_asleep) || run.heads_asleep < 0
    || !Number.isSafeInteger(run.heads_hold)
    || run.heads_buy + run.heads_sell + run.heads_hold !== run.n_personas) return
  // readersSummary counts awake HOLDs only. The ledger includes sleepers.
  const trades = { date: run.simulation_date, sold: run.heads_sell, bought: run.heads_buy,
    held: run.heads_hold - run.heads_asleep }
  return validTrades(trades) ? trades : undefined
}

function returnsFor(symbol: string, record?: CrowdRecord) {
  const rec = record?.record
  if (!rec || rec.symbol !== symbol || !rec.population_id || !validDate(rec.last_day)) return
  const stats = { date: rec.last_day, days: rec.n_days_scored,
    crowd: rec.crowd_pnl_pct, hold: rec.buy_and_hold_pct }
  return validReturns(stats) ? stats : undefined
}

export function summarize(symbol: string, latest?: CrowdLatest, record?: CrowdRecord) {
  const trades = tradesFor(symbol, latest)
  const returns = returnsFor(symbol, record)
  if (!trades || !returns || trades.date !== returns.date
    || latest?.run.population_id !== record?.record.population_id) return
  return { ...trades, ...returns }
}

// Without a snapshot, retain independently available counters on a partial outage.
// Never splice together two closes. Partial results are never persisted.
export function partialText(symbol: string, latest?: CrowdLatest, record?: CrowdRecord) {
  const trades = tradesFor(symbol, latest)
  const returns = returnsFor(symbol, record)
  if (trades && returns) return stripText()
  return formatParts(trades, returns)
}

export function stripText(s?: HomeStats) {
  return formatParts(s, s)
}

function formatParts(t?: Trades, r?: Returns) {
  return {
    date: t?.date ?? r?.date ?? 'Close pending',
    trades: t ? `sold ${t.sold} · bought ${t.bought} · held ${t.held}` : 'Loading…',
    days: r ? `${r.days} days` : 'Loading…',
    returns: r ? `${pctSigned(r.crowd)} · ${pctSigned(r.hold)}` : 'Loading…',
  }
}
