import { useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { ApiBoundary, Caption, ErrorNote, Loading } from '../components/ui/DataState'
import { Reveal } from '../components/ui/Reveal'
import { Row, Stat } from '../components/ui/Stat'
import { ActionBadge, ModeBadge, TrapBadge, VerdictBadge } from '../components/ui/VerdictBadge'
import { METRICS } from '../data/metrics'
import { archetypeLabel } from '../data/personalities'
import { SITE } from '../data/site'
import { useApi } from '../hooks/useApi'
import type { CrowdDay, CrowdRecord, Newspaper, PersonDay } from '../lib/api'
import { NEWSPAPER_SECTIONS, SENTIMENT_KEYS, TRAP_LABEL } from '../lib/api'
import { btc, num, numSigned, ofN, pct, pctSigned, ratioPct, ratioPctSigned, usd, usdSigned } from '../lib/format'

const TONE_TEXT = {
  bullish: 'text-bullish',
  bearish: 'text-bearish',
  accent: 'text-signature-soft',
  warn: 'text-warn',
  neutral: 'text-ink',
} as const

function DatePicker({
  dates,
  selected,
  onChange,
}: {
  dates: string[]
  selected: string
  onChange: (d: string) => void
}) {
  const i = dates.indexOf(selected)
  const prev = i > 0 ? dates[i - 1] : null
  const next = i >= 0 && i < dates.length - 1 ? dates[i + 1] : null
  return (
    <div className="flex flex-wrap items-center gap-3">
      <button
        type="button"
        disabled={!prev}
        onClick={() => prev && onChange(prev)}
        aria-label="Previous stored day"
        className="border border-line p-2 text-ink-dim transition-colors hover:border-ink hover:text-ink disabled:opacity-40"
      >
        <ChevronLeft size={16} />
      </button>
      <label className="num text-[11px] uppercase tracking-wider text-ink-faint">
        stored day
        <select
          value={selected}
          onChange={(e) => onChange(e.target.value)}
          className="num ml-3 border border-line bg-panel px-3 py-2 text-sm text-ink"
        >
          {[...dates].reverse().map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
      </label>
      <button
        type="button"
        disabled={!next}
        onClick={() => next && onChange(next)}
        aria-label="Next stored day"
        className="border border-line p-2 text-ink-dim transition-colors hover:border-ink hover:text-ink disabled:opacity-40"
      >
        <ChevronRight size={16} />
      </button>
      <span className="num text-[11px] text-ink-faint">{dates.length} stored days</span>
    </div>
  )
}

function PayoffMatrix({ day }: { day: CrowdDay }) {
  const rows = [...day.payoff_matrix].sort((a, b) => a.shock_pct - b.shock_pct)
  const side = day.run.trap_side
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[560px] text-left text-sm">
        <thead>
          <tr className="border-b border-line text-ink-faint">
            {['shock', 'forced sell', 'sellers', 'forced buy', 'buyers'].map((h) => (
              <th key={h} className="num px-4 py-3 text-[10px] font-medium uppercase tracking-wider">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const exposed =
              (side === 'shorts_exposed' && r.shock_pct > 0) || (side === 'longs_exposed' && r.shock_pct < 0)
            return (
              <tr key={r.shock_pct} className={`border-b border-line/50 last:border-0 ${exposed ? 'bg-panel-2/70' : ''}`}>
                <td className="num px-4 py-3 font-bold text-ink">
                  {pctSigned(r.shock_pct, 0)}
                  {exposed && <span className="ml-2 text-[10px] uppercase tracking-wider text-warn">exposed</span>}
                </td>
                <td className="num px-4 py-3 text-bearish">{usd(r.forced_sell_usd)}</td>
                <td className="num px-4 py-3 text-ink-dim">{r.n_forced_sellers}</td>
                <td className="num px-4 py-3 text-bullish">{usd(r.forced_buy_usd)}</td>
                <td className="num px-4 py-3 text-ink-dim">{r.n_forced_buyers}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function AnalystNote({ day }: { day: CrowdDay }) {
  const n = day.narrative
  if (!day.has_note) {
    return (
      <ErrorNote
        what="the analyst note"
        detail={n.fallback_reason ? `note unavailable: ${n.fallback_reason}` : 'note unavailable for this day'}
      />
    )
  }
  const parts: { title: string; text?: string }[] = [
    { title: 'The market maker', text: n.market_maker_read },
    { title: 'The payoff matrix', text: n.game_theory_read },
    { title: 'The crowd', text: n.crowd_read },
    { title: 'What changed', text: n.what_changed },
  ]
  return (
    <article className="panel p-6 sm:p-8">
      <div className="flex flex-wrap items-center gap-3">
        <Badge tone="signature">analyst note</Badge>
        <span className="num text-[11px] uppercase tracking-wider text-ink-faint">
          {n.model ?? 'model n/a'} · explains, never votes{n.is_fallback ? ' · fallback' : ''}
        </span>
      </div>
      <div className="mt-5 grid gap-6 sm:grid-cols-2">
        {parts.map((p) => (
          <div key={p.title}>
            <h3 className="num text-xs uppercase tracking-[0.16em] text-signature">{p.title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-ink-dim">{p.text?.trim() || 'n/a'}</p>
          </div>
        ))}
      </div>
      {n.watch_tomorrow && n.watch_tomorrow.length > 0 && (
        <div className="mt-6 border-t border-line/60 pt-5">
          <h3 className="num text-xs uppercase tracking-[0.16em] text-signature">Watch tomorrow</h3>
          <ul className="mt-3 space-y-2.5">
            {n.watch_tomorrow.map((w) => (
              <li key={w} className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim">
                <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-accent" />
                {w}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="num mt-6 border-t border-line/60 pt-4 text-xs font-medium uppercase tracking-wider text-warn">
        {n.disclaimer || SITE.noteDisclaimer}
      </p>
    </article>
  )
}

function WhatTheyRead({ date, day }: { date: string; day: CrowdDay }) {
  const paper = useApi<Newspaper>(`/newspaper/${date}`)
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_280px]">
      <ApiBoundary state={paper} what="the day's newspaper" lines={6}>
        {(p) => (
          <div className="space-y-3">
            <p className="num text-[11px] uppercase tracking-wider text-ink-faint">
              {p.sources_ok} of {p.sources_total} sources answered · {p.sections_present.length} of{' '}
              {NEWSPAPER_SECTIONS.length} sections present
            </p>
            {NEWSPAPER_SECTIONS.map((s) => {
              const text = p.digest[s.id]
              return (
                <details key={s.id} className="panel group">
                  <summary className="flex cursor-pointer items-center justify-between gap-3 px-5 py-3.5 text-sm font-medium text-ink">
                    {s.label}
                    <span className="num text-[10px] uppercase tracking-wider text-ink-faint">
                      {text ? 'open' : 'empty'}
                    </span>
                  </summary>
                  <p className="border-t border-line/60 px-5 py-4 text-sm leading-relaxed text-ink-dim">
                    {text ?? 'This section was empty on the stored paper — the people who read it saw a labeled empty page.'}
                  </p>
                </details>
              )
            })}
            {p.warnings.length > 0 && (
              <ul className="num space-y-1 text-xs text-warn">
                {p.warnings.map((w) => (
                  <li key={w}>warning · {w}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </ApiBoundary>

      <div className="space-y-4">
        <div className="panel p-5">
          <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">sentiment · from the digest</p>
          <div className="mt-2">
            {SENTIMENT_KEYS.map((k) => (
              <Row key={k.id} label={k.label}>
                {numSigned(day.sentiment[k.id] ?? null, 2)}
              </Row>
            ))}
          </div>
        </div>
        <div className="panel p-5">
          <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">market snapshot</p>
          <div className="mt-2">
            <Row label="close">{usd(day.market.close ?? day.run.close)}</Row>
            <Row label="24h">{pctSigned(day.market.price_change_24h_pct ?? null)}</Row>
            <Row label="7d">{pctSigned(day.market.price_change_7d_pct ?? null)}</Row>
            <Row label="rsi">{num(day.market.rsi ?? null, 1)}</Row>
            <Row label="volatility">{pct(day.market.volatility ?? null)}</Row>
            <Row label="regime">{day.market.vol_regime ?? 'n/a'}</Row>
          </div>
        </div>
      </div>
    </div>
  )
}

function PeopleTable({ people }: { people: PersonDay[] }) {
  const [open, setOpen] = useState<Set<string>>(() => new Set())
  const toggle = (code: string) =>
    setOpen((prev) => {
      const next = new Set(prev)
      if (next.has(code)) next.delete(code)
      else next.add(code)
      return next
    })
  const HEAD = ['person', 'archetype', 'model', 'action', 'trigger', 'order', 'equity', 'P&L', 'mood']
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[900px] text-left text-sm">
        <thead>
          <tr className="border-b border-line text-ink-faint">
            {HEAD.map((h) => (
              <th key={h} className="num px-3 py-3 text-[10px] font-medium uppercase tracking-wider">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {people.map((p) => {
            const isOpen = open.has(p.code)
            return (
              <PersonRows key={p.code} p={p} isOpen={isOpen} onToggle={() => toggle(p.code)} cols={HEAD.length} />
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function PersonRows({
  p,
  isOpen,
  onToggle,
  cols,
}: {
  p: PersonDay
  isOpen: boolean
  onToggle: () => void
  cols: number
}) {
  return (
    <>
      <tr className="border-b border-line/50">
        <td className="num px-3 py-2.5">
          <button
            type="button"
            onClick={onToggle}
            aria-expanded={isOpen}
            className="font-bold text-ink underline decoration-line underline-offset-4 hover:decoration-ink"
          >
            {p.code}
          </button>
        </td>
        <td className="px-3 py-2.5 text-ink-dim">{archetypeLabel(p.archetype)}</td>
        <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.model}</td>
        <td className="px-3 py-2.5">
          <ActionBadge action={p.action} fallback={p.fallback} />
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.trigger}</td>
        <td className={`num px-3 py-2.5 ${p.order_usd > 0 ? 'text-bullish' : p.order_usd < 0 ? 'text-bearish' : 'text-ink-dim'}`}>
          {usdSigned(p.order_usd)}
          {p.capped && <span className="ml-1 text-[10px] uppercase text-warn">capped</span>}
        </td>
        <td className="num px-3 py-2.5 text-ink">{usd(p.equity_usd)}</td>
        <td className={`num px-3 py-2.5 ${p.pnl_pct === null ? 'text-ink-dim' : p.pnl_pct >= 0 ? 'text-bullish' : 'text-bearish'}`}>
          {pctSigned(p.pnl_pct)}
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.mood}</td>
      </tr>
      {isOpen && (
        <tr className="border-b border-line/50 bg-panel-2/50">
          <td colSpan={cols} className="px-3 py-3">
            <p className="text-sm italic leading-relaxed text-ink">“{p.journal || 'no journal line stored'}”</p>
            <p className="num mt-2 text-[11px] text-ink-faint">
              requested {pct(p.requested_pct, 1)} · executed {pct(p.executed_pct, 1)} · confidence{' '}
              {num(p.confidence, 2)} · realized P&L {usdSigned(p.realized_pnl_usd)} · drawdown{' '}
              {pct(p.drawdown_pct)} · latency {num(p.latency_s, 1)}s · cost ${num(p.cost_usd, 4)}
              {p.fallback ? ` · fallback: ${p.fallback_reason || 'reason not stored'}` : ''}
            </p>
          </td>
        </tr>
      )}
    </>
  )
}

export function Today() {
  const [params, setParams] = useSearchParams()
  const record = useApi<CrowdRecord>('/crowd/record')
  const dates = useMemo(
    () => (record.status === 'ok' ? record.data.equity.dates : []),
    [record],
  )
  const requested = params.get('date')
  const selected = requested ?? (dates.length > 0 ? dates[dates.length - 1] : null)
  const day = useApi<CrowdDay>(selected ? `/crowd/days/${selected}` : null)

  const setDate = (d: string) => setParams({ date: d })

  return (
    <>
      <PageHeader
        eyebrow="Today"
        title="One day of the crowd"
        lede="What 36 people did with their money, what the ledger filled, what the market-maker book absorbed, and what the payoff matrix says would be forced at a shock — then the analyst note that explains those numbers without changing them. Every figure is the stored run; nothing here is typed by hand."
      />

      <Section>
        <div className="flex flex-wrap items-end justify-between gap-5">
          {record.status === 'ok' && dates.length > 0 && selected ? (
            <DatePicker dates={dates} selected={selected} onChange={setDate} />
          ) : record.status === 'error' ? (
            <ErrorNote what="the list of stored days" detail={record.detail} httpStatus={record.httpStatus} />
          ) : record.status === 'ok' ? (
            <p className="text-sm text-ink-dim">No day has been stored yet. The record starts with the first one.</p>
          ) : (
            <Loading lines={1} className="w-72" />
          )}
        </div>

        <div className="mt-8">
          <ApiBoundary state={day} what={selected ? `the run for ${selected}` : 'the run'} lines={8}>
            {(d) => <DayView day={d} date={selected ?? d.run.simulation_date} />}
          </ApiBoundary>
        </div>
      </Section>
    </>
  )
}

function DayView({ day, date }: { day: CrowdDay; date: string }) {
  const r = day.run
  const verdictTone = r.verdict === 'bullish' ? 'bullish' : r.verdict === 'bearish' ? 'bearish' : 'dim'
  return (
    <div className="space-y-16">
      {/* verdict card */}
      <Reveal>
        <div className="panel p-6 sm:p-8">
          <div className="flex flex-wrap items-center gap-3">
            <span className="num text-xs uppercase tracking-[0.16em] text-ink-faint">{r.simulation_date}</span>
            <ModeBadge mode={r.mode} />
            <VerdictBadge verdict={r.verdict} />
            <TrapBadge side={r.trap_side} />
            <span className="num text-xs text-ink-faint">
              {r.symbol} · close {usd(r.close)}
            </span>
          </div>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="verdict" value={r.verdict} tone={verdictTone} sub={`margin ±${ratioPct(r.verdict_margin, 0)} of equity`} />
            <Stat
              label="net flow · share of equity"
              value={ratioPctSigned(r.flow_ratio)}
              sub={`${usdSigned(r.net_flow_usd)} on ${usd(r.crowd_equity_usd)} of equity`}
              tone={r.flow_ratio > 0 ? 'bullish' : r.flow_ratio < 0 ? 'bearish' : 'dim'}
            />
            <Stat label="heads · buy / sell / hold" value={`${r.heads_buy} / ${r.heads_sell} / ${r.heads_hold}`} sub={`of ${r.n_personas} people · ${ofN(r.n_fallback, r.n_personas)} fallbacks`} />
            <Stat label="crowd-implied move" value={pctSigned(r.crowd_implied_move_pct)} sub="what the net flow implies at the stored impact coefficient" size="md" />
          </div>
          {day.n_runs_stored > 1 && (
            <Caption>this day was run {day.n_runs_stored} times — the newest run is shown; the others stay in the record</Caption>
          )}
        </div>
      </Reveal>

      {/* flows, herding, book */}
      <Reveal>
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="panel p-5">
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">flows</p>
            <div className="mt-2">
              <Row label="bought">{usd(r.buy_usd)}</Row>
              <Row label="sold">{usd(r.sell_usd)}</Row>
              <Row label="net flow">{usdSigned(r.net_flow_usd)}</Row>
              <Row label="gross flow">{usd(r.gross_flow_usd)}</Row>
              <Row label="activity · gross ÷ equity">{ratioPct(r.activity_ratio)}</Row>
              <Row label="fee">{r.payload.fee_bps !== undefined ? `${r.payload.fee_bps} bps` : 'n/a'}</Row>
            </div>
          </div>
          <div className="panel p-5">
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">herding</p>
            <div className="mt-2">
              <Row label="headcount herding">{num(r.headcount_herding, 3)}</Row>
              <Row label="capital herding">{num(r.capital_herding, 3)}</Row>
              <Row label="called">{ofN(r.n_called, r.n_personas)}</Row>
              <Row label="fallbacks">{ofN(r.n_fallback, r.n_personas)}</Row>
            </div>
            <p className="mt-4 text-xs leading-relaxed text-ink-faint">
              n/a means unmeasured: alignment of a crowd that did not trade is not zero.
            </p>
          </div>
          <div className="panel p-5">
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">market-maker book</p>
            <div className="mt-2">
              <Row label="inventory">{btc(r.market_maker.inventory_btc, 4)}</Row>
              <Row label="cash">{usd(r.market_maker.cash_usd)}</Row>
              <Row label="equity">{usdSigned(r.market_maker.equity_usd)}</Row>
              <Row label="fees earned">{usd(r.market_maker.fee_income_usd)}</Row>
            </div>
            <p className="mt-4 text-xs leading-relaxed text-ink-faint">
              The book takes the other side of the net flow and is marked to the close.
            </p>
          </div>
        </div>
      </Reveal>

      {/* payoff matrix */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">Payoff matrix · trap side {TRAP_LABEL[r.trap_side]}</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-dim">
          What the crowd’s own loss tolerances would force at each shock, computed from the wallets after today’s
          fills. The exposed side is the one carrying more forced flow.
        </p>
        <div className="mt-5">
          <PayoffMatrix day={day} />
        </div>
      </Reveal>

      {/* analyst note */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">The analyst note</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-dim">
          Written after the numbers, from the numbers only. It may not contain a figure that is not in its input,
          and it makes no forecast.
        </p>
        <div className="mt-5">
          <AnalystNote day={day} />
        </div>
      </Reveal>

      {/* what they read */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">What they read</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-dim">
          The six-section paper written on {date}. Each person read only their own sections at their own depth.
        </p>
        <div className="mt-5">
          <WhatTheyRead date={date} day={day} />
        </div>
      </Reveal>

      {/* people */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">The {day.people.length} people</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-dim">
          One row per person: the order the model returned, the trigger it named, and the wallet after the fill.
          Click a code to read the journal line in their own words.
        </p>
        <div className="mt-5">
          <PeopleTable people={day.people} />
        </div>
      </Reveal>

      {/* warnings and cost */}
      <Reveal>
        <div className="panel p-5">
          <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">warnings</p>
          {r.warnings.length === 0 ? (
            <p className="mt-2 text-sm text-ink-dim">none stored for this run</p>
          ) : (
            <ul className="num mt-2 space-y-1 text-sm text-warn">
              {r.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          )}
          <Caption>
            run cost ${num(r.cost_usd, 4)} · {r.n_called} model calls · generated {r.generated_at ?? 'n/a'}
          </Caption>
        </div>
      </Reveal>

      {/* explainers */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">Reading the numbers</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-dim">
          Every number on this page, decoded — with today’s value as the example. If a number cannot be explained,
          it does not ship.
        </p>
        <div className="mt-5 grid gap-5 sm:grid-cols-2">
          {METRICS.map((m) => (
            <article key={m.id} className="panel flex h-full flex-col p-6">
              <div className="flex items-baseline justify-between gap-3">
                <h3 className="num text-xs uppercase tracking-[0.16em] text-ink-faint">{m.label}</h3>
                <span className={`num text-right text-base font-bold ${TONE_TEXT[m.tone]}`}>{m.sample(r)}</span>
              </div>
              <p className="mt-4 text-sm leading-relaxed text-ink-dim">{m.plain}</p>
              <p className="mt-3 flex-1 text-sm leading-relaxed text-ink">
                <span className="num mr-2 text-[10px] uppercase tracking-wider text-signature">why it matters</span>
                {m.why}
              </p>
            </article>
          ))}
        </div>
        <p className="num mt-8 text-xs uppercase tracking-wider text-warn/80">{SITE.disclaimer}</p>
      </Reveal>
    </div>
  )
}
