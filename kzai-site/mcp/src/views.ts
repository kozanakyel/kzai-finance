/**
 * What an agent may read of a KZAI answer: the crowd by temperament, never one
 * simulated person. Every view is a whitelist over the API's JSON. Persona
 * codes become temperaments, texts are scrubbed of codes, and journals,
 * reading notes, evidence quotes, belief notes, life stories, follow lists and
 * single wallets never leave the API answer. Groups smaller than two people
 * (single-person subtypes) are not reported.
 */
import { LABELS, TEMPERAMENTS, scrub, scrubDeep, temperamentOf } from './scrub'

type Raw = Record<string, any>

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const round = (v: number, d = 2) => Math.round(v * 10 ** d) / 10 ** d
const pick = (src: Raw | null | undefined, keys: readonly string[]): Raw => {
  const out: Raw = {}
  for (const k of keys) if (src && k in src) out[k] = src[k]
  return out
}
const count = (into: Record<string, number>, key: unknown) => {
  const k = key === null || key === undefined || key === '' ? 'none' : String(key)
  into[k] = (into[k] ?? 0) + 1
}

export const MODE_MEANING = {
  live: 'simulated on the day, before the next close was known',
  replay: 'written afterwards from the same inputs the crowd would have had that day',
} as const

export const VERDICT_RULE =
  "The verdict is arithmetic over the crowd's simulated trades: bullish when net flow (bought minus sold) is above +1% of the crowd's equity, bearish below -1%, otherwise neutral. It is a fact about simulated money, not a forecast."

export const HOW_SCORED =
  "KZAI's scorecard: only bullish and bearish days are calls. A call is right when the next close moved the same way (by sign alone; a zero move is a miss). Neutral days are not calls; 'flat' counts the neutral days whose next close stayed inside the band. One horizon only: the next day. The newest day waits for its next close."

const NOTE_KEYS = ['crowd_read', 'what_changed', 'watch_tomorrow', 'game_theory_read', 'market_maker_read', 'crowd_memory'] as const
const MARKET_KEYS = ['close', 'rsi', 'volatility', 'vol_regime', 'price_change_24h_pct', 'price_change_7d_pct'] as const
const SENTIMENT_KEYS = ['overall', 'asset', 'trader', 'fed', 'politics'] as const
const DID_KEYS = [
  'n_personas', 'heads_buy', 'heads_sell', 'heads_hold', 'heads_asleep', 'buy_usd', 'sell_usd', 'net_flow_usd',
  'gross_flow_usd', 'crowd_equity_usd', 'flow_ratio', 'activity_ratio', 'headcount_herding', 'capital_herding',
  'crowd_implied_move_pct', 'n_reflex_orders', 'deposits_usd', 'trap_side', 'pent_up_buy_usd', 'pent_up_sell_usd',
] as const
const SCORED_KEYS = ['population_id', 'first_day', 'last_day', 'days_scored', 'mode_counts', 'calls', 'directional', 'neutral', 'money'] as const

/** The analyst note is written by a model on KZAI's side; scrubbed of codes. */
function analystNote(narrative: Raw | null | undefined) {
  if (!narrative) return null
  return {
    written_by: "a language model on KZAI's side, from the day's numbers; attribute it, do not treat it as a finding",
    is_fallback: narrative.is_fallback ?? null,
    ...scrubDeep(pick(narrative, NOTE_KEYS)),
  }
}

type TempRow = {
  temperament: string
  n: number
  said: { bullish: number; bearish: number; unclear: number; no_read: number }
  did: { buys: number; sells: number; holds: number; asleep: number; buy_usd: number | null; sell_usd: number | null; net_usd: number | null }
  orders_placed_by: { own_decision: number; standing_order: number; standing_order_kinds: Record<string, number> }
  moods: Record<string, number>
  conviction: Record<string, number>
}

/** One stored day, by temperament. From /crowd/days/{symbol}/{day}. */
export function dayView(raw: Raw) {
  const run: Raw = raw.run ?? {}
  const payload: Raw = run.payload ?? {}
  const belief: Raw = payload.belief ?? {}
  const rows = new Map<string, TempRow>()
  const row = (t: string): TempRow => {
    let r = rows.get(t)
    if (!r) {
      r = {
        temperament: t,
        n: 0,
        said: { bullish: 0, bearish: 0, unclear: 0, no_read: 0 },
        did: { buys: 0, sells: 0, holds: 0, asleep: 0, buy_usd: null, sell_usd: null, net_usd: null },
        orders_placed_by: { own_decision: 0, standing_order: 0, standing_order_kinds: {} },
        moods: {},
        conviction: {},
      }
      rows.set(t, r)
    }
    return r
  }
  for (const t of TEMPERAMENTS) row(t)
  for (const p of (raw.people ?? []) as Raw[]) {
    const t = typeof p.archetype === 'string' ? p.archetype : temperamentOf(p.code) ?? 'unknown'
    const r = row(t)
    r.n += 1
    const read = String(p.read ?? '').toLowerCase()
    if (read === 'bullish' || read === 'bearish' || read === 'unclear') r.said[read] += 1
    else r.said.no_read += 1
    const action = String(p.action ?? '').toUpperCase()
    if (action === 'BUY') r.did.buys += 1
    else if (action === 'SELL') r.did.sells += 1
    else r.did.holds += 1
    if (p.asleep) r.did.asleep += 1
    if (action === 'BUY' || action === 'SELL') {
      const trigger = String(p.trigger ?? '').toLowerCase()
      const source = String(p.order_source ?? '').toLowerCase()
      const standing = source === 'reflex' || source === 'schedule' || !['', 'judgement', 'none'].includes(trigger)
      if (standing) {
        r.orders_placed_by.standing_order += 1
        count(r.orders_placed_by.standing_order_kinds, trigger || source)
      } else r.orders_placed_by.own_decision += 1
    }
    count(r.moods, p.mood)
    if (!p.asleep) count(r.conviction, p.conviction)
  }
  for (const f of (payload.cohort_flows ?? []) as Raw[]) {
    if (typeof f.archetype !== 'string') continue
    const r = row(f.archetype)
    r.did.buy_usd = num(f.buy_usd)
    r.did.sell_usd = num(f.sell_usd)
    r.did.net_usd = num(f.net_usd)
  }
  const byTemperament = [...rows.values()].filter((r) => r.n > 0 || r.did.net_usd !== null)

  const messages = (raw.messages ?? []) as Raw[]
  const messageKinds: Record<string, number> = {}
  for (const m of messages) count(messageKinds, m.kind)

  return {
    date: run.simulation_date ?? null,
    crowd: run.population_id ?? null,
    mode: run.mode ?? null,
    close_the_crowd_saw: num(run.close),
    market: pick(raw.market ?? payload.market, MARKET_KEYS),
    sentiment_the_crowd_saw: pick(raw.sentiment ?? payload.sentiment, SENTIMENT_KEYS),
    verdict: run.verdict ?? null,
    verdict_margin: num(run.verdict_margin),
    said: {
      note: 'What people said: each one\'s read of the day. Counts of people.',
      ...pick(belief, ['heads_bullish', 'heads_bearish', 'heads_unclear', 'heads_no_read', 'belief_balance']),
    },
    did: { note: 'What people did: heads and simulated dollars.', ...pick(run, DID_KEYS) },
    by_temperament: byTemperament,
    standing_orders_filled: ((payload.reflex_fills ?? []) as Raw[]).map((f) => ({
      temperament: temperamentOf(f.code) ?? 'unknown',
      order: f.name ?? null,
      side: f.side ?? null,
      usd: num(f.usd),
    })),
    forced_flows_at_shocks: ((run.forced_flows ?? []) as Raw[]).map((f) =>
      pick(f, ['shock_pct', 'forced_sell_usd', 'forced_buy_usd', 'n_forced_sellers', 'n_forced_buyers']),
    ),
    cash_share_before_orders: num(raw.rule_check?.cash_share),
    market_maker_book: pick(run.market_maker, ['inventory_units', 'cash_usd', 'equity_usd', 'fee_income_usd']),
    messages: { n: messages.length, by_kind: messageKinds },
    newspaper_sections_present: payload.newspaper_sections_present ?? raw.sections_present ?? null,
    analyst_note: analystNote(raw.narrative ?? payload.narrative),
  }
}

/** The day's ledger patterns, by temperament. From /crowd/story/{symbol}/{day}. */
export function storyView(raw: Raw) {
  const story: Raw = raw.story ?? {}
  const groups = new Map<string, { pattern: string; temperament: string; n: number; usd: number; sold_by: Record<string, number> }>()
  for (const t of (story.tags ?? []) as Raw[]) {
    const temperament = typeof t.archetype === 'string' ? t.archetype : temperamentOf(t.code) ?? 'unknown'
    const key = `${t.pattern}|${temperament}`
    let g = groups.get(key)
    if (!g) {
      g = { pattern: String(t.pattern), temperament, n: 0, usd: 0, sold_by: {} }
      groups.set(key, g)
    }
    g.n += 1
    g.usd = round(g.usd + (num(t.usd) ?? 0))
    if (t.by) count(g.sold_by, t.by)
  }
  // The API sends `copied` as leader -> [followers].
  const copied = new Map<string, number>()
  const raw_copied = story.copied
  if (raw_copied && typeof raw_copied === 'object' && !Array.isArray(raw_copied)) {
    for (const [leader, followers] of Object.entries(raw_copied as Record<string, unknown>)) {
      for (const f of Array.isArray(followers) ? followers : [followers]) {
        const k = `${temperamentOf(leader) ?? 'unknown'}|${temperamentOf(f) ?? 'unknown'}`
        copied.set(k, (copied.get(k) ?? 0) + 1)
      }
    }
  }
  return {
    move_pct: num(story.move_pct),
    candle_pct: num(story.candle_pct),
    counts: story.counts ?? null,
    by_pattern_and_temperament: [...groups.values()].map((g) => (Object.keys(g.sold_by).length ? g : { ...g, sold_by: undefined })),
    copied: [...copied.entries()].map(([k, n]) => {
      const [leader, follower] = k.split('|')
      return { leader_temperament: leader, follower_temperament: follower, n }
    }),
  }
}

/** The newest run's identity. From /crowd/latest/{symbol}. */
export function latestView(raw: Raw) {
  const run: Raw = raw.run ?? {}
  return {
    date: run.simulation_date ?? null,
    crowd: run.population_id ?? null,
    mode: run.mode ?? null,
    verdict: run.verdict ?? null,
    verdict_line: typeof raw.verdict_line === 'string' ? scrub(raw.verdict_line) : null,
    n_days_stored: raw.n_days_stored ?? null,
  }
}

/** The paper the crowd read. It holds no persona data. From /newspaper/{symbol}/{day}. */
export function newspaperView(raw: Raw) {
  return pick(raw, ['date', 'generated_at', 'headlines', 'digest', 'sections_present', 'sources_ok', 'sources_total', 'warnings'])
}

/** The record by temperament, and the equity curve against holding. From /crowd/record/{symbol}. */
export function recordView(raw: Raw) {
  const record: Raw = raw.record ?? {}
  const kept: Raw = {}
  for (const [k, v] of Object.entries(record)) {
    if (k === 'models' || k === 'total_cost_usd' || k === 'subtype_cohorts') continue
    kept[k] = v
  }
  kept.cohorts = ((record.cohorts ?? []) as Raw[]).map((row) => {
    const out: Raw = {}
    for (const [k, v] of Object.entries(row)) {
      if (k === 'n_fallback' || k === 'subtype') continue
      out[k === 'archetype' ? 'temperament' : k] = v
    }
    return out
  })
  const eq: Raw = raw.equity ?? {}
  const dates: string[] = eq.dates ?? []
  return {
    record: kept,
    is_credible: raw.is_credible ?? null,
    min_credible_sample: raw.min_credible_sample ?? null,
    equity: {
      columns: ['date', 'close', 'crowd_equity_usd', 'buy_and_hold_equity_usd', 'market_maker_equity_usd'],
      rows: dates.map((d, i) => [d, eq.closes?.[i] ?? null, eq.crowd_equity?.[i] ?? null, eq.buy_and_hold_equity?.[i] ?? null, eq.mm_equity?.[i] ?? null]),
    },
  }
}

type ScoredDay = { date: string; verdict: string; mode: string; day_move_pct: number | null; next_move_pct: number | null; hit: boolean | null }

/** Every crowd's scorecard, whole. From /crowd/scorecard/{symbol}. */
type CrowdScore = Raw & { population_id?: string; days: ScoredDay[] }
export type Scorecard = { live_population: string | null; crowds: CrowdScore[] }

export function scorecardView(raw: Raw): Scorecard {
  return {
    live_population: (raw.live_population as string) ?? null,
    crowds: ((raw.crowds ?? []) as Raw[]).map((c) => ({
      ...pick(c, SCORED_KEYS),
      days: ((c.days ?? []) as Raw[]).map((d) => pick(d, ['date', 'verdict', 'mode', 'day_move_pct', 'next_move_pct', 'hit']) as ScoredDay),
    })),
  }
}

export function crowdScore(score: Scorecard, crowd?: string) {
  const id = crowd ?? score.live_population
  return score.crowds.find((c) => c.population_id === id) ?? null
}

/** The calls of one crowd and how they turned out, the other crowds in one line each. */
export function scorecardFor(score: Scorecard, crowd?: string) {
  const c = crowdScore(score, crowd)
  if (!c) return null
  const band = (c.neutral as Raw | undefined)?.band_pct ?? 1
  const calls = c.days.filter((d) => d.verdict === 'bullish' || d.verdict === 'bearish')
  const directional = (c.directional ?? {}) as Raw
  return {
    how_scored: HOW_SCORED,
    crowd: c.population_id,
    is_live_crowd: c.population_id === score.live_population,
    ...pick(c as Raw, ['first_day', 'last_day', 'days_scored', 'mode_counts', 'calls', 'directional', 'neutral', 'money']),
    hit_rate_pct: directional.n ? round((directional.hits / directional.n) * 100, 1) : null,
    every_call: calls,
    wrong_days: calls.filter((d) => d.hit === false).map((d) => `${d.date} (${d.mode})`),
    neutral_days_that_moved_more_than_band: c.days
      .filter((d) => d.verdict === 'neutral' && typeof d.next_move_pct === 'number' && Math.abs(d.next_move_pct) > band)
      .map((d) => ({ date: d.date, mode: d.mode, next_move_pct: d.next_move_pct })),
    other_crowds: score.crowds
      .filter((o) => o.population_id !== c.population_id)
      .map((o) => pick(o as Raw, ['population_id', 'first_day', 'last_day', 'days_scored', 'mode_counts', 'calls', 'directional', 'money'])),
  }
}

/** The crowd by temperament now: how many, their money, mood, loss tolerance and patience. From /crowd/people/{symbol}. */
export function peopleView(raw: Raw) {
  const groups = new Map<string, Raw[]>()
  for (const p of (raw.people ?? []) as Raw[]) {
    const t = typeof p.archetype === 'string' ? p.archetype : temperamentOf(p.code) ?? 'unknown'
    if (!groups.has(t)) groups.set(t, [])
    groups.get(t)!.push(p)
  }
  const median = (xs: number[]) => {
    if (!xs.length) return null
    const s = [...xs].sort((a, b) => a - b)
    const m = Math.floor(s.length / 2)
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
  }
  const sum = (ps: Raw[], k: string) => ps.reduce((s, p) => s + (num(p[k]) ?? 0), 0)
  const order = [...TEMPERAMENTS.filter((t) => groups.has(t)), ...[...groups.keys()].filter((t) => !(TEMPERAMENTS as readonly string[]).includes(t))]
  const rows = order.map((t) => {
    const ps = groups.get(t)!
    const equity = sum(ps, 'equity_usd')
    const cash = sum(ps, 'cash_usd')
    const tolerance = ps.map((p) => num(p.loss_tolerance_pct)).filter((x): x is number => x !== null)
    const patience = ps.map((p) => num(p.patience_days)).filter((x): x is number => x !== null)
    const subtypes: Record<string, number> = {}
    const moods: Record<string, number> = {}
    for (const p of ps) {
      count(subtypes, p.subtype)
      count(moods, p.mood)
    }
    return {
      temperament: t,
      label: LABELS[t] ?? t,
      n: ps.length,
      subtypes,
      equity_usd: round(equity),
      cash_usd: round(cash),
      cash_share_pct: equity ? round((cash / equity) * 100, 1) : null,
      btc_held: round(sum(ps, 'units'), 4),
      n_holding_coins: ps.filter((p) => (num(p.units) ?? 0) > 0).length,
      avg_pnl_pct: round(sum(ps, 'pnl_pct') / ps.length),
      moods,
      median_loss_tolerance_pct: tolerance.length ? round(median(tolerance)!) : null,
      median_patience_days: patience.length ? round(median(patience)!, 1) : null,
    }
  })
  const totalEquity = rows.reduce((s, r) => s + r.equity_usd, 0)
  return {
    as_of: raw.as_of ?? null,
    crowd: raw.population ?? null,
    n_people: rows.reduce((s, r) => s + r.n, 0),
    total_equity_usd: round(totalEquity),
    temperaments: rows.map((r) => ({ ...r, share_of_money_pct: totalEquity ? round((r.equity_usd / totalEquity) * 100, 1) : null })),
  }
}
