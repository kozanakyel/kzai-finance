import { PAPER_V4 } from '../data/paper'
import { useCallback, type ReactNode } from 'react'
import { useCoin } from '../hooks/useCoin'
import { CoinMark } from '../components/layout/CoinMenu'
import { ChevronDown } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'

import { BookSpark, CROWD_LINE, EquityChart, shortDate } from '../components/diagrams/EquityChart'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { CallLegend, RIGHT, WRONG, cardFor, dayOfMonth, signedPct } from '../components/ui/CallStrip'
import { FollowHeadline, FollowKey, FollowNote } from '../components/record/FollowCompare'
import { SealedSection } from '../components/record/Sealed'
import { SimpleRules, rulesTitle } from '../components/record/SimpleRules'
import { CredibilityBanner } from '../components/ui/CredibilityBanner'
import { ApiBoundary, Caption } from '../components/ui/DataState'
import { PopulationBadge } from '../components/ui/PopulationBadge'
import { Reveal } from '../components/ui/Reveal'
import { archetypeHex, archetypeLabel } from '../data/personalities'
import { POPULATIONS, SCORING_RULES } from '../data/trackRecord'
import { LINE, followLines } from '../lib/follow'
import { tippedDays } from '../lib/flowSplit'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import { usePopulation } from '../hooks/usePopulation'
import type { CohortPnL, CrowdDay, CrowdRecord, CrowdScorecard, ScoredDay, Scorecard } from '../lib/api'
import { num, ofN, pctSigned, ratioPct, titleCase, usd, usdSigned } from '../lib/format'

function Th({ children, right = false }: { children: string; right?: boolean }) {
  return (
    <th className={`num px-4 py-3 text-[10px] font-medium uppercase tracking-wider ${right ? 'text-right' : ''}`}>
      {children}
    </th>
  )
}

function CohortTable({ rows, subtype = false }: { rows: CohortPnL[]; subtype?: boolean }) {
  const anyDeposits = rows.some((c) => c.deposits_usd > 0)
  const anyPersona = rows.some((c) => c.n_asleep > 0 || c.n_reflex_orders > 0)
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[820px] text-left text-sm">
        <thead>
          <tr className="border-b border-hair text-ink-faint">
            <Th>cohort</Th>
            {subtype && <Th>sub-type</Th>}
            <Th right>people</Th>
            <Th right>start</Th>
            <Th right>end</Th>
            {anyDeposits && <Th right>deposits</Th>}
            <Th right>P&L</Th>
            <Th right>buys</Th>
            <Th right>sells</Th>
            <Th right>holds</Th>
            {anyPersona && <Th right>asleep</Th>}
            {anyPersona && <Th right>reflexes</Th>}
            <Th right>fallbacks</Th>
          </tr>
        </thead>
        <tbody>
          {rows.map((c) => (
            <tr key={`${c.archetype}-${c.subtype ?? ''}`} className="border-b border-hair/50 last:border-0">
              <td className="px-4 py-3 font-medium text-ink">{archetypeLabel(c.archetype)}</td>
              {subtype && <td className="num px-4 py-3 text-xs text-ink-soft">{c.subtype ? titleCase(c.subtype) : 'n/a'}</td>}
              <td className="num px-4 py-3 text-right text-ink-soft">{c.n_personas}</td>
              <td className="num px-4 py-3 text-right text-ink-soft">{usd(c.start_equity_usd)}</td>
              <td className="num px-4 py-3 text-right text-ink">{usd(c.end_equity_usd)}</td>
              {anyDeposits && <td className="num px-4 py-3 text-right text-ink-soft">{usd(c.deposits_usd)}</td>}
              <td className={`num px-4 py-3 text-right font-bold ${c.pnl_pct === null ? 'text-ink-soft' : c.pnl_pct >= 0 ? 'text-bullish' : 'text-bearish'}`}>
                {pctSigned(c.pnl_pct)}
              </td>
              <td className="num px-4 py-3 text-right text-ink-soft">{c.n_buys}</td>
              <td className="num px-4 py-3 text-right text-ink-soft">{c.n_sells}</td>
              <td className="num px-4 py-3 text-right text-ink-soft">{c.n_holds}</td>
              {anyPersona && <td className="num px-4 py-3 text-right text-ink-soft">{c.n_asleep}</td>}
              {anyPersona && <td className="num px-4 py-3 text-right text-ink-soft">{c.n_reflex_orders}</td>}
              <td className="num px-4 py-3 text-right text-ink-soft">{c.n_fallback}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ArchiveLine({ shown }: { shown: string }) {
  const others = POPULATIONS.filter((p) => p.id !== shown)
  const here = POPULATIONS.find((p) => p.id === shown)
  if (others.length === 0) return null
  return (
    <p className="num text-xs leading-relaxed text-ink-soft">
      Showing <strong className="text-ink">{here?.label ?? 'this crowd'}</strong>. Also on record:{' '}
      {others.map((p, i) => (
        <span key={p.id}>
          {i > 0 ? ' · ' : ''}
          <Link to={`/record?population=${p.id}`} className="text-signature underline decoration-line underline-offset-4 hover:decoration-signature">
            {p.label}
          </Link>
        </span>
      ))}
      . Each crowd starts from fresh wallets and is scored on its own days; nothing is pooled.
    </p>
  )
}

const COIN: Record<string, string> = { BTCUSDT: 'Bitcoin', ETHUSDT: 'Ethereum', STRKUSDT: 'Starknet' }

function lostOrMade(v: number): string {
  return v < 0 ? 'lost' : 'made'
}

function absPct(v: number, digits = 1): string {
  return `${Math.abs(v).toFixed(digits)}%`
}

function dayRange(first: string | null, last: string | null): string {
  if (!first || !last) return 'n/a'
  const y = last.slice(0, 4)
  return `${shortDate(first, false)} → ${shortDate(last, false)} ${y}`
}

function modeLine(counts: Record<string, number>): string {
  return Object.entries(counts)
    .sort((a, b) => (a[0] === 'replay' ? -1 : b[0] === 'replay' ? 1 : 0))
    .map(([k, v]) => `${v} ${k === 'replay' ? 'replayed' : k}`)
    .join(', ')
}

function Fold({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="group overflow-hidden rounded-none border-[1.5px] border-ink">
      <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 bg-panel-2 px-5 py-3.5 text-[15px] font-semibold text-ink">
        <span>{title}</span>
        <ChevronDown size={18} aria-hidden className="shrink-0 transition-transform group-open:rotate-180" />
      </summary>
      <div className="border-t border-hair bg-bg p-4 sm:p-5">{children}</div>
    </details>
  )
}

function Head({ eyebrow, title, children }: { eyebrow: string; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col gap-3">
      <p className="num text-[13px] uppercase tracking-[0.08em] text-sea">{eyebrow}</p>
      <h2 className="font-display text-[28px] font-light leading-[1.08] text-ink sm:text-[40px]">{title}</h2>
      {children && <p className="max-w-3xl text-base leading-relaxed text-ink-soft">{children}</p>}
    </div>
  )
}

/** Which way each stored day was run. The record only carries the counts, so a
 *  mixed record is checked at its one boundary: the last replay and the first
 *  live day. If either does not match, the page says nothing per day. */
function useDayModes(data: CrowdRecord): (string | null)[] {
  const SYMBOL = useCoin().symbol
  const { withPop } = usePopulation()
  const { record: r, equity } = data
  const n = equity.dates.length
  const counts = Object.entries(r.mode_counts)
  const nReplay = r.mode_counts.replay ?? 0
  const nLive = r.mode_counts.live ?? 0
  const mixed = counts.length === 2 && nReplay > 0 && nLive > 0 && nReplay + nLive === n
  const before = useApi<CrowdDay>(mixed ? withPop(`/crowd/days/${SYMBOL}/${equity.dates[nReplay - 1]}`) : null)
  const after = useApi<CrowdDay>(mixed ? withPop(`/crowd/days/${SYMBOL}/${equity.dates[nReplay]}`) : null)
  if (counts.length === 1 && counts[0][1] === n) return equity.dates.map(() => counts[0][0])
  if (mixed && before.status === 'ok' && after.status === 'ok' && before.data.run.mode === 'replay' && after.data.run.mode === 'live') {
    return equity.dates.map((_, i) => (i < nReplay ? 'replay' : 'live'))
  }
  return equity.dates.map(() => null)
}

function cohortNote(c: CohortPnL, rows: CohortPnL[]): string {
  const maxSells = Math.max(...rows.map((x) => x.n_sells))
  const maxBuys = Math.max(...rows.map((x) => x.n_buys))
  const base =
    c.n_buys > c.n_sells
      ? `bought ${c.n_buys} ${c.n_buys === 1 ? 'time' : 'times'}, ${c.n_sells === 0 ? 'never sold' : `sold ${c.n_sells}`}`
      : `sold ${c.n_sells} ${c.n_sells === 1 ? 'time' : 'times'}, ${c.n_buys === 0 ? 'never bought' : `bought ${c.n_buys}`}`
  if (c.n_sells > 0 && c.n_sells === maxSells) return `${base} — the most selling of any cohort`
  if (c.n_buys > 0 && c.n_buys === maxBuys) return `${base} — the most buying of any cohort`
  if (c.n_asleep > 0) return `${base} · ${c.n_asleep} person-days asleep`
  return base
}

function CohortBars({ rows, hold }: { rows: CohortPnL[]; hold: number | null }) {
  const scored = rows.filter((c): c is CohortPnL & { pnl_pct: number } => c.pnl_pct !== null)
  const vals = [...scored.map((c) => c.pnl_pct), ...(hold === null ? [] : [hold])]
  if (vals.length === 0) return null
  const oneSide = vals.every((v) => v <= 0) || vals.every((v) => v >= 0)
  const losses = vals.every((v) => v <= 0)
  // One-sided: bars grow from the left by size. Mixed: bars leave a zero line.
  const m = Math.max(...vals.map(Math.abs)) * 1.08 || 1
  const lo = Math.min(0, ...vals) * 1.08
  const hi = Math.max(0, ...vals) * 1.08
  const pos = (v: number) => (oneSide ? (Math.abs(v) / m) * 100 : ((v - lo) / (hi - lo || 1)) * 100)
  const zero = oneSide ? 0 : pos(0)
  return (
    <div className="flex flex-col rounded-none border border-hair px-4 py-4 sm:px-6">
      <p className="num pb-2 text-[11.5px] uppercase tracking-[0.06em] text-ink-faint">
        P&L net of deposits · {oneSide ? (losses ? 'bar = loss' : 'bar = gain') : 'bars from zero'}
        {hold !== null && <span className="text-ink"> · dashed = holding {pctSigned(hold)}</span>}
      </p>
      {[...scored].sort((a, b) => b.pnl_pct - a.pnl_pct).map((c) => {
        const p = pos(c.pnl_pct)
        const left = Math.min(zero, p)
        const width = Math.abs(p - zero)
        return (
          <div key={c.archetype} className="flex flex-wrap items-center gap-x-5 gap-y-2 border-b border-hair py-3 last:border-0">
            <div className="flex max-w-[240px] flex-[1_1_200px] items-center gap-2.5">
              <span className="size-3.5 shrink-0 rounded-full" style={{ backgroundColor: archetypeHex(c.archetype) }} aria-hidden />
              <span className="flex flex-col">
                <span className="text-[15px] font-semibold text-ink">{archetypeLabel(c.archetype)}</span>
                <span className="num text-[11.5px] text-ink-faint">
                  {c.n_personas} {c.n_personas === 1 ? 'person' : 'people'} · {usdSigned(c.pnl_usd)}
                </span>
              </span>
            </div>
            <div className="flex min-w-0 flex-[999_1_260px] flex-col gap-1.5">
              <div className="relative h-[26px]">
                {!oneSide && <span className="absolute inset-y-0 border-l border-ink-faint" style={{ left: `${zero}%` }} aria-hidden />}
                <span
                  className="absolute top-[3px] h-5 rounded"
                  style={{ left: `${left}%`, width: `${width}%`, backgroundColor: archetypeHex(c.archetype), opacity: 0.9 }}
                  aria-hidden
                />
                <span className="num absolute top-[3px] text-sm font-semibold text-ink" style={{ left: `calc(${Math.max(zero, p)}% + 8px)` }}>
                  {pctSigned(c.pnl_pct)}
                </span>
                {hold !== null && (
                  <span className="absolute -inset-y-1.5 border-l-2 border-dashed border-ink" style={{ left: `${pos(hold)}%` }} aria-hidden />
                )}
              </div>
              <span className="text-[13.5px] text-ink-soft">{cohortNote(c, rows)}</span>
            </div>
          </div>
        )
      })}
    </div>
  )
}

function CorrRow({ label, plain, v }: { label: string; plain: string; v: number | null }) {
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-b border-hair py-2.5 last:border-0">
      <span className="flex flex-[1_1_220px] flex-col">
        <span className="text-[14.5px] font-semibold text-ink">{label}</span>
        <span className="text-[12.5px] text-ink-faint">{plain}</span>
      </span>
      <span className="relative h-8 flex-[1_1_160px]" aria-hidden>
        <span className="absolute inset-x-0 top-[10px] h-0.5 bg-line" />
        <span className="absolute left-1/2 top-[3px] h-4 border-l-[1.5px] border-ink-faint" />
        {v !== null && <span className="absolute top-1 size-3.5 rounded-full bg-terracotta" style={{ left: `calc(${((v + 1) / 2) * 100}% - 7px)` }} />}
        <span className="num absolute left-0 top-[18px] text-[10px] text-ink-faint">−1</span>
        <span className="num absolute right-0 top-[18px] text-[10px] text-ink-faint">+1</span>
      </span>
      <span className="num w-16 shrink-0 text-right text-sm font-semibold text-ink">{v === null ? 'n/a' : `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(3)}`}</span>
    </div>
  )
}

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

function DayCell({ d, band }: { d: ScoredDay; band: number }) {
  const tipped = tippedDays([d]).length > 0
  const label = (
    <span className={`num text-[9px] ${tipped ? 'border-b-2 border-saffron text-paper' : 'text-[#a89d8f]'}`}>{dayOfMonth(d.date)}</span>
  )
  const note = tipped ? `; own decisions alone read ${d.own_verdict}` : ''
  if (d.verdict === 'neutral') {
    const flat = Math.abs(d.next_move_pct) <= band
    return (
      <span className="flex w-[26px] flex-col items-center gap-[3px]" title={`${d.date}: said nothing, next close ${signedPct(d.next_move_pct)}${note}`}>
        <span className={`size-5 rounded-full border-[1.5px] bg-[#2a2a2a] ${flat ? 'border-solid border-[#8a8a8a]' : 'border-dashed border-terracotta'}`} />
        {label}
      </span>
    )
  }
  return (
    <span
      className="flex w-[26px] flex-col items-center gap-[3px]"
      title={`${d.date}: said ${d.verdict === 'bullish' ? 'up' : 'down'}, next close ${signedPct(d.next_move_pct)}, ${d.hit ? 'right' : 'wrong'}${note}`}
    >
      <span className="inline-flex size-6 items-center justify-center rounded-md text-[13px] text-white" style={{ backgroundColor: d.hit ? RIGHT : WRONG }}>
        {d.verdict === 'bullish' ? '▲' : '▼'}
      </span>
      {label}
    </span>
  )
}

function Tile({ k, v, sub, lead = false, quiet = false }: { k: string; v: string; sub: string; lead?: boolean; quiet?: boolean }) {
  return (
    <div
      className={`flex min-w-0 flex-col gap-0.5 rounded-none px-4 py-3.5 sm:px-[18px] sm:py-4 ${
        lead ? 'bg-paper text-ink' : `border bg-transparent ${quiet ? 'border-dashed border-paper/15 text-paper-dim' : 'border-paper/15 text-paper'}`
      }`}
    >
      <span className={`num text-[10.5px] uppercase tracking-[0.06em] ${lead ? 'text-ink-soft' : 'text-paper-dim'}`}>{k}</span>
      <span className={`font-display font-light leading-[1.05] ${lead ? 'text-[34px] sm:text-[40px]' : quiet ? 'text-[22px]' : 'text-[24px] sm:text-[26px]'}`}>{v}</span>
      <span className={`text-[12.5px] leading-snug ${lead ? 'text-ink-soft' : 'text-paper-dim'}`}>{sub}</span>
    </div>
  )
}

/** Did the crowd see it coming: its calls scored by sign at the next close,
 *  neutral days shown but not counted. Dark band, so it reads as the turn
 *  from money to foresight. */
function Foresight({ c, label, r }: { c: CrowdScorecard; label: string; r: CrowdRecord['record'] }) {
  const { href } = usePopulation()
  const d = c.directional
  const band = c.neutral.band_pct
  const tipped = tippedDays(c.days)
  const months = c.days.reduce<{ key: string; name: string; days: ScoredDay[] }[]>((acc, day) => {
    const key = day.date.slice(0, 7)
    const last = acc[acc.length - 1]
    if (last && last.key === key) last.days.push(day)
    else acc.push({ key, name: MONTHS[Number(day.date.slice(5, 7)) - 1], days: [day] })
    return acc
  }, [])
  const title = d.n === 0 ? 'It has not picked a side yet.' : `When it picked a side, it was right ${d.hits} time${d.hits === 1 ? '' : 's'} in ${d.n}.`
  const sizes = d.avg_move_when_right_pct !== null && d.avg_move_when_wrong_pct !== null
  const smallRight = sizes && d.avg_move_when_right_pct! < d.avg_move_when_wrong_pct!
  return (
    <section aria-label="Did the crowd see it coming?" className="flex flex-col gap-5 rounded-none bg-ink p-5 text-paper sm:gap-6 sm:p-8">
      <div className="flex flex-col gap-3">
        <p className="num text-[11.5px] uppercase tracking-[0.08em] text-sea-light">Did the crowd see it coming?</p>
        <h2 className="max-w-4xl font-display text-[28px] font-light leading-[1.08] sm:text-[42px]">{title}</h2>
        <p className="max-w-3xl text-[15.5px] leading-relaxed text-paper-dim">
          A call is right when the next close moved its way, by any amount. Days the crowd said “neutral” are not calls and are not counted.
          {smallRight && ' It was right on smaller moves and wrong on bigger ones, so read the count with that in mind.'}
        </p>
      </div>
      <div className="flex flex-wrap items-stretch gap-4">
        <div className="flex min-w-0 flex-[3_1_520px] flex-col gap-4 rounded-none border border-paper/15 bg-transparent p-4 sm:p-[22px]">
          <span className="num text-[11.5px] uppercase tracking-[0.08em] text-sea-light">
            Every day of {label} · {c.days_scored}
          </span>
          {months.map((m) => (
            <div key={m.key} className="flex flex-col gap-2">
              <span className="num text-[11px] uppercase tracking-[0.06em] text-[#a89d8f]">{m.name}</span>
              <div className="flex flex-wrap gap-x-1 gap-y-1.5">
                {m.days.map((day) => (
                  <DayCell key={day.date} d={day} band={band} />
                ))}
              </div>
            </div>
          ))}
          <span className="flex flex-col gap-1.5">
            <CallLegend dark />
            <span className="num flex flex-wrap gap-x-3.5 gap-y-1.5 text-[11px] text-paper-dim">
              <span className="inline-flex items-center gap-1.5">
                <span className="size-[11px] rounded-full border-[1.5px] border-[#8a8a8a] bg-[#2a2a2a]" />
                said nothing, price within {band}%
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="size-[11px] rounded-full border-[1.5px] border-dashed border-terracotta bg-[#2a2a2a]" />
                said nothing, price moved more
              </span>
              {tipped.length > 0 && (
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-[11px] border-b-2 border-saffron" />
                  automatic orders tipped the verdict
                </span>
              )}
            </span>
          </span>
          {tipped.length > 0 && (
            <p className="max-w-3xl text-[13.5px] leading-relaxed text-paper-dim">
              On {tipped.length} of {c.days_scored} days the verdict reads differently without the automatic orders (stops, targets,
              rebalancing, schedules):{' '}
              {tipped.map((day, i) => (
                <span key={day.date}>
                  {i > 0 && ', '}
                  <Link to={href('/today', { date: day.date })} className="whitespace-nowrap text-paper underline decoration-paper/40 underline-offset-4 hover:decoration-paper">
                    {shortDate(day.date, false)}
                  </Link>
                </span>
              ))}
              . The calls and their score stay as they were stored.
            </p>
          )}
        </div>
        <div className="flex min-w-0 flex-[2_1_280px] flex-col gap-3">
          <Tile lead k="calls right" v={d.n === 0 ? 'none yet' : `${d.hits} of ${d.n}`} sub={`up ${d.bullish.hits} of ${d.bullish.n} · down ${d.bearish.hits} of ${d.bearish.n}`} />
          {sizes && (
            <Tile
              k="size of the move"
              v={`${d.avg_move_when_right_pct!.toFixed(2)}% · ${d.avg_move_when_wrong_pct!.toFixed(2)}%`}
              sub="average next-day move when right · when wrong"
            />
          )}
          {c.money.crowd_pnl_pct !== null && c.money.hold_pct !== null && (
            <Tile k="money, same days" v={`${signedPct(c.money.crowd_pnl_pct)} · ${signedPct(c.money.hold_pct)}`} sub={`the crowd · holding ${COIN[r.symbol] ?? r.symbol}`} />
          )}
          <Tile quiet k="said nothing" v={`${c.neutral.n} day${c.neutral.n === 1 ? '' : 's'}`} sub={`not counted · ${c.neutral.flat} of them the price stayed within ${band}%`} />
        </div>
      </div>
    </section>
  )
}

function RecordView({ data, card }: { data: CrowdRecord; card: CrowdScorecard | null }) {
  const { requested } = usePopulation()
  // The home page links here, and the section only exists once the record has loaded.
  const { hash } = useLocation()
  const rulesRef = useCallback((el: HTMLElement | null) => { if (el && hash === '#simple-rules') el.scrollIntoView() }, [hash])
  const { record: r, is_credible, min_credible_sample, equity } = data
  const modes = useDayModes(data)
  const coin = COIN[r.symbol] ?? r.symbol
  const nPeople = r.cohorts.reduce((s, c) => s + c.n_personas, 0)
  const personDays = r.n_runs * nPeople
  const crowd = r.crowd_pnl_pct
  const hold = r.buy_and_hold_pct
  const diff = crowd !== null && hold !== null ? crowd - hold : null
  const scored = r.cohorts.filter((c) => c.pnl_pct !== null) as (CohortPnL & { pnl_pct: number })[]
  const ranked = [...scored].sort((a, b) => b.pnl_pct - a.pnl_pct)
  const best = ranked[0]
  const worst = ranked[ranked.length - 1]
  const beat = hold === null ? 0 : scored.filter((c) => c.pnl_pct > hold).length

  const corrs = [r.corr_activity_absret, r.corr_flow_nextret].filter((v): v is number => v !== null)
  const weak = corrs.length > 0 && corrs.every((v) => Math.abs(v) < 0.2)
  const follow = followLines(equity.dates, equity.buy_and_hold_equity, card)
  const popLabel = POPULATIONS.find((p) => p.id === r.population_id)?.label ?? r.population_id

  return (
    <div className="space-y-16 sm:space-y-20">
      {(requested || !is_credible) && (
        <div className="flex flex-col gap-4">
          <PopulationBadge nPeople={nPeople || undefined} requested={requested} resetTo="/record" />
          {!is_credible && <CredibilityBanner nScored={r.n_days_scored} floor={min_credible_sample} />}
        </div>
      )}

      {/* the record in one line */}
      <Reveal>
        <section aria-label="The record in one line" className="flex flex-col gap-5 bg-black p-5 text-paper sm:gap-6 sm:p-8">
          <div className="flex flex-col gap-2.5">
            <p className="num text-[11.5px] uppercase leading-relaxed tracking-[0.08em] text-sea-light">
              {POPULATIONS.find((p) => p.id === r.population_id)?.label ?? r.population_id} · {nPeople} people · {dayRange(r.first_day, r.last_day)} ·{' '}
              {r.n_days_scored} days scored ({modeLine(r.mode_counts)})
            </p>
            <p className="max-w-4xl font-display text-[26px] font-light leading-[1.12] sm:text-[40px]">
              {crowd === null || hold === null
                ? `Over ${r.n_days_scored} days, the crowd’s P&L is not scored yet.`
                : `Over ${r.n_days_scored} days the crowd ${lostOrMade(crowd)} ${absPct(crowd)}. Simply holding ${coin} ${lostOrMade(hold)} ${absPct(hold)}.`}
            </p>
          </div>
          <div className="grid grid-cols-2 gap-2.5 sm:gap-3 lg:grid-cols-4">
            {[
              ['the crowd', pctSigned(crowd), `${usd(r.crowd_start_equity_usd)} → ${usd(r.crowd_end_equity_usd)}${r.crowd_deposits_usd > 0 ? ` · ${usd(r.crowd_deposits_usd)} deposited, not counted` : ''}`],
              [`holding ${coin}`, pctSigned(hold), equity.closes.length > 1 ? `close ${usd(equity.closes[0])} → ${usd(equity.closes[equity.closes.length - 1])}` : 'the same days'],
              ['difference', diff === null ? 'n/a' : `${diff >= 0 ? '+' : '−'}${Math.abs(diff).toFixed(2)} pts`, diff === null ? 'not scored' : diff >= 0 ? 'the crowd did better than holding' : 'the crowd trailed holding'],
              ['the market maker', usdSigned(r.mm_pnl_usd), `of which ${usd(r.mm_fee_income_usd)} fees · from ${usd(r.mm_start_equity_usd)}`],
            ].map(([k, v, sub]) => (
              <div key={k} className="flex min-w-0 flex-col gap-1 rounded-xl border border-paper/15 px-3.5 py-3 sm:px-4 sm:py-3.5">
                <span className="num text-[11px] uppercase tracking-[0.08em] text-sea-light">{k}</span>
                <span className="font-display text-[22px] font-light leading-tight sm:text-[28px]">{v}</span>
                <span className="text-[12.5px] leading-snug text-paper-dim">{sub}</span>
              </div>
            ))}
          </div>
          {hold !== null && (
            <p className="text-[13px] leading-relaxed text-paper-dim">
              Simulated money, real closes.{' '}
              {hold < 0
                ? `${coin} fell over this window; a falling market rewards anyone who sells, so read the gap with that in mind.`
                : `${coin} rose over this window; a rising market rewards anyone who holds, so read the gap with that in mind.`}
            </p>
          )}
        </section>
      </Reveal>

      {/* the same days, by rules that need no crowd */}
      {card && card.days_scored > 0 && (
        <section id="simple-rules" ref={rulesRef} aria-label="Next to simple rules" className="scroll-mt-24">
          <Reveal>
            <Head eyebrow="Next to simple rules" title={rulesTitle(card)} />
            <div className="mt-6">
              <SimpleRules card={card} record={r} coinName={coin} />
            </div>
          </Reveal>
        </section>
      )}

      {r.symbol === 'BTCUSDT' && r.population_id === 'crowd-v3' && (
        <a href={PAPER_V4.pdfUrl} target="_blank" rel="noopener noreferrer" className="text-sm font-semibold text-signature underline">
          Report IV · Who Called the Sell-Off? · 43 live decisions through 20 December 2026 (PDF)
        </a>
      )}

      {/* the money, day by day */}
      <Reveal>
        <Head
          eyebrow="The money, day by day"
          title={crowd === null || hold === null ? 'The crowd against holding.' : crowd < 0 && hold < 0 && crowd > hold ? 'Down with the market, by less.' : crowd > hold ? 'Ahead of holding.' : 'Behind holding.'}
        />
        <div className="mt-6 flex flex-wrap items-stretch gap-5">
          <div className="min-w-0 flex-[999_1_320px]">
            <EquityChart
              dates={equity.dates}
              crowd={equity.crowd_equity}
              hold={equity.buy_and_hold_equity}
              closes={equity.closes}
              start={r.crowd_start_equity_usd}
              modes={modes}
              deposits={r.crowd_deposits_usd}
              followers={
                follow
                  ? [
                      { key: 'every', label: 'every call', color: LINE.every, values: follow.every.values },
                      { key: 'up', label: 'up only', color: LINE.upOnly, values: follow.upOnly.values },
                    ]
                  : []
              }
            />
          </div>
          <div className="flex max-w-[420px] flex-[1_1_280px] flex-col gap-2.5 rounded-none border border-hair p-5">
            <p className="num text-[11.5px] uppercase tracking-[0.08em] text-sea">The other side of the trade</p>
            <p className="font-display text-[34px] font-light leading-none text-ink">{usdSigned(r.mm_pnl_usd)}</p>
            <p className="text-sm leading-relaxed text-ink-soft">
              The market maker started at {usd(r.mm_start_equity_usd)} and took the other side of every net order.{' '}
              {usd(r.mm_fee_income_usd)} of it is fees; the rest is the inventory it held, marked to each close.
            </p>
            <BookSpark equity={equity.mm_equity} fees={equity.mm_fee_income} />
            <p className="num text-[11.5px] text-ink-faint">
              <span className="font-semibold text-sea">——</span> book equity &nbsp; <span className="font-semibold">- - -</span> fees earned
            </p>
          </div>
        </div>
        {follow && crowd !== null && hold !== null && (
          <div className="mt-5 rounded-none border border-hair p-4 sm:p-6">
            <p className="num mb-1.5 text-[11.5px] uppercase tracking-[0.08em] text-sea">What if someone only followed the calls?</p>
            <p className="mb-3 max-w-3xl text-[15px] leading-relaxed text-ink-soft">
              The red line is the crowd’s own money. The saffron and light-blue lines are two people who never think for themselves and only act on the
              crowd’s daily call, each with one simple rule.
            </p>
            <div className="flex flex-wrap items-stretch gap-x-9 gap-y-5">
              <div className="min-w-0 flex-[1.5_1_420px]">
                <FollowKey lines={follow} crowdPct={crowd} holdPct={hold} people={r.cohorts.reduce((sum, c) => sum + c.n_personas, 0) || null} crowdColor={CROWD_LINE} />
              </div>
              <FollowHeadline lines={follow} holdPct={hold} className="flex-[1_1_280px]" />
            </div>
            <div className="mt-4">
              <FollowNote days={equity.dates.length} live={modes.filter((m) => m === 'live').length || null} holdPct={hold} shaded={false} />
            </div>
          </div>
        )}
      </Reveal>

      {/* who lost least */}
      {ranked.length > 0 && (
        <Reveal>
          <Head
            eyebrow={best.pnl_pct < 0 ? 'Who lost least' : 'Who did best'}
            title={`${hold === null ? '' : beat === scored.length ? 'Every cohort beat holding. ' : beat === 0 ? 'No cohort beat holding. ' : `${beat} of ${scored.length} cohorts beat holding. `}${archetypeLabel(best.archetype)} ${best.pnl_pct < 0 ? 'lost least' : 'made most'}.`}
          >
            {r.cohorts.length} kinds of people over the same {r.n_days_scored} days. {archetypeLabel(best.archetype)}{' '}
            {best.pnl_pct < 0 ? 'lost' : 'made'} {absPct(best.pnl_pct, 2)} ({best.n_sells} sells, {best.n_buys} buys);{' '}
            {archetypeLabel(worst.archetype)} {worst.pnl_pct < 0 ? 'lost' : 'made'} {absPct(worst.pnl_pct, 2)} ({worst.n_buys} buys, {worst.n_sells} sells).
          </Head>
          <div className="mt-6">
            <CohortBars rows={r.cohorts} hold={hold} />
          </div>
          <div className="mt-5">
            <Fold title={`The full cohort table${r.subtype_cohorts.length > 0 ? ` and the ${r.subtype_cohorts.length} sub-type${r.subtype_cohorts.length === 1 ? '' : 's'}` : ''}`}>
              <CohortTable rows={r.cohorts} />
              <Caption>
                Decisions are person-days over the window: {r.n_runs} runs × the cohort’s head count ({personDays} in all
                {r.n_asleep > 0 ? `, ${r.n_asleep} of them asleep` : ''}). P&L is marked to real closes and net of deposits; a
                reflex order is one the person’s own stop, target or schedule placed in code.
              </Caption>
              {r.subtype_cohorts.length > 0 && (
                <div className="mt-6">
                  <CohortTable rows={r.subtype_cohorts} subtype />
                  <Caption>Same scoring, one row per sub-type. Small cohorts carry their head count so a single wallet never reads as a trend.</Caption>
                </div>
              )}
            </Fold>
          </div>
        </Reveal>
      )}

      {/* did they see it coming */}
      {card && (
        <Reveal>
          <Foresight c={card} label={popLabel} r={r} />
        </Reveal>
      )}

      {/* sealed on Bitcoin: the chain of daily fingerprints */}
      <Reveal>
        <SealedSection />
      </Reveal>

      {/* small print */}
      <Reveal>
        <p className="num text-[13px] uppercase tracking-[0.08em] text-sea">Small print</p>
        <div className="num mt-4 flex flex-col gap-1 text-[13px] leading-relaxed text-ink-soft">
          {r.models.map((m) => (
            <p key={m.model}>
              {m.model.split(':').pop()} · {m.n_decisions} decisions · {m.n_fallback} fallbacks · buy {ratioPct(m.action_shares.BUY ?? null, 1)} · sell{' '}
              {ratioPct(m.action_shares.SELL ?? null, 1)} · hold {ratioPct(m.action_shares.HOLD ?? null, 1)} · {num(m.mean_latency_s, 2)} s · ${num(m.cost_usd, 2)}
            </p>
          ))}
          <p>total model cost over the record ${num(r.total_cost_usd, 2)}</p>
        </div>
        <div className="mt-5 flex flex-col gap-4">
          <Fold title={`Does their trading lead the move? · correlations, n = ${r.n_corr}`}>
            <p className="text-sm leading-relaxed text-ink-soft">
              {corrs.length === 0
                ? 'Not enough day pairs yet; a correlation is never invented from fewer points than it needs.'
                : `Over ${r.n_corr} day pairs the crowd’s trading ${weak ? 'did not lead' : 'showed some link to'} the next move. 0 means no link.`}
            </p>
            <div className="mt-3">
              <CorrRow label="Busy days vs big moves" plain="did they trade more before the market moved a lot?" v={r.corr_activity_absret} />
              <CorrRow label="Net buying vs next day" plain="did their buying lead the next close?" v={r.corr_flow_nextret} />
            </div>
          </Fold>
          <Fold title={`How this page is scored · ${SCORING_RULES.length} rules`}>
            <ul className="space-y-3">
              {SCORING_RULES.map((rule) => (
                <li key={rule} className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-soft">
                  <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-accent" />
                  {rule}
                </li>
              ))}
            </ul>
          </Fold>
          <Fold title="Per model, the full table">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead>
                  <tr className="border-b border-hair text-ink-faint">
                    <Th>model</Th>
                    <Th right>decisions</Th>
                    <Th right>fallbacks</Th>
                    <Th right>buy</Th>
                    <Th right>sell</Th>
                    <Th right>hold</Th>
                    <Th right>latency</Th>
                    <Th right>cost</Th>
                  </tr>
                </thead>
                <tbody>
                  {r.models.map((m) => (
                    <tr key={m.model} className="border-b border-hair/50 last:border-0">
                      <td className="num px-4 py-3 text-ink">{m.model}</td>
                      <td className="num px-4 py-3 text-right text-ink-soft">{m.n_decisions}</td>
                      <td className="num px-4 py-3 text-right text-ink-soft">{ofN(m.n_fallback, m.n_decisions)}</td>
                      <td className="num px-4 py-3 text-right text-ink-soft">{ratioPct(m.action_shares.BUY ?? null, 1)}</td>
                      <td className="num px-4 py-3 text-right text-ink-soft">{ratioPct(m.action_shares.SELL ?? null, 1)}</td>
                      <td className="num px-4 py-3 text-right text-ink-soft">{ratioPct(m.action_shares.HOLD ?? null, 1)}</td>
                      <td className="num px-4 py-3 text-right text-ink-soft">{num(m.mean_latency_s, 2)}s</td>
                      <td className="num px-4 py-3 text-right text-ink-soft">${num(m.cost_usd, 4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Caption>Action shares are of that model’s decisions over the window. Total model cost over the record: ${num(r.total_cost_usd, 4)}.</Caption>
          </Fold>
          <ArchiveLine shown={r.population_id} />
        </div>
      </Reveal>
    </div>
  )
}

export function Record() {
  const coin = useCoin()
  const SYMBOL = coin.symbol
  usePageMeta('Record', 'Every KZAI run scored against the real closes that followed, with every rate shown as x of n and the misses kept.')
  const { requested, withPop } = usePopulation()
  const rec = useApi<CrowdRecord>(withPop(`/crowd/record/${SYMBOL}`))
  const score = useApi<Scorecard>(`/crowd/scorecard/${SYMBOL}`)
  return (
    <>
      <PageHeader
        eyebrow={<><CoinMark coin={coin} size={18} />{`Record · ${coin.name} arena`}</>}
        title="Scores with their denominators."
        lede="Every stored day is marked to the real close that followed. Misses stay in, every rate shows how many days it comes from, and each crowd starts from fresh wallets."
      />
      <Section>
        {rec.status === 'error' && requested && (
          <div className="mb-6">
            <ArchiveLine shown={requested} />
          </div>
        )}
        <ApiBoundary state={rec} what={requested ? 'the archived record' : 'the scored record'} lines={8}>
          {(data) => <RecordView data={data} card={cardFor(score.status === 'ok' ? score.data.crowds : undefined, data.record.population_id)} />}
        </ApiBoundary>
      </Section>
    </>
  )
}
