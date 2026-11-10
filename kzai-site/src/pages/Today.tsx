import { useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { DayStory } from '../components/sections/DayStory'
import { Badge } from '../components/ui/Badge'
import { ApiBoundary, Caption, ErrorNote, Loading } from '../components/ui/DataState'
import { PopulationBadge } from '../components/ui/PopulationBadge'
import { Reveal } from '../components/ui/Reveal'
import { Row, Stat } from '../components/ui/Stat'
import { ActionBadge, ModeBadge, TrapBadge, VerdictBadge } from '../components/ui/VerdictBadge'
import { METRICS } from '../data/metrics'
import { archetypeLabel } from '../data/personalities'
import { SITE } from '../data/site'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import { usePopulation } from '../hooks/usePopulation'
import type { CrowdDay, CrowdRecord, Message, MessageRound, Newspaper, PersonDay, ToolCall, ToolCalls } from '../lib/api'
import { MESSAGE_ROUND_LABEL, MORNING_PAPER_SINCE, ORDER_SOURCE_LABEL, PIPELINE_TIME, SECTION_LABEL, SENTIMENT_KEYS, TRAP_LABEL, SYMBOL, paperSections } from '../lib/api'
import { citationsBySection, frontPageItems, quoters, sectionLayout } from '../lib/newspaper'
import {
  coins,
  num,
  numSigned,
  ofN,
  pct,
  pctSigned,
  ratioPct,
  ratioPctSigned,
  titleCase,
  usd,
  usdSigned,
} from '../lib/format'

const TONE_TEXT = {
  bullish: 'text-bullish',
  bearish: 'text-bearish',
  accent: 'text-signature-soft',
  warn: 'text-warn',
  neutral: 'text-ink',
} as const

const NO_JUDGEMENT = 'n/a'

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
  const { withPop } = usePopulation()
  const paper = useApi<Newspaper>(withPop(`/newspaper/${SYMBOL}/${date}`))
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_280px]">
      <ApiBoundary state={paper} what="the day's newspaper" lines={6}>
        {(p) => <PaperTeaser paper={p} day={day} date={date} />}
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

/** The front of the day's paper, linking to the whole edition on /newspaper. */
function PaperTeaser({ paper, day, date }: { paper: Newspaper; day: CrowdDay; date: string }) {
  const { href } = usePopulation()
  const cites = citationsBySection(day)
  const order = paperSections(paper.digest).map((s) => s.id)
  const lead = order
    .filter((id) => id !== 'front_page' && paper.digest[id])
    .sort((a, b) => quoters(cites.get(b)).length - quoters(cites.get(a)).length || order.indexOf(a) - order.indexOf(b))[0]
  const front = paper.digest.front_page ? frontPageItems(paper.digest.front_page).slice(0, 4) : []
  const n = lead ? quoters(cites.get(lead)).length : 0
  return (
    <div className="panel flex flex-col gap-5 self-start p-6 sm:p-8">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b-[3px] border-double border-ink pb-3">
        {date < MORNING_PAPER_SINCE ? (
          <p className="num text-2xl font-semibold uppercase leading-none tracking-[0.04em] sm:text-3xl">Wire briefings</p>
        ) : (
          <p className="font-display text-3xl font-bold leading-none sm:text-4xl">
            <span className="mr-[0.2em] font-normal italic">The</span>Morning Paper
          </p>
        )}
        <p className="num text-[11px] uppercase tracking-wider text-ink-faint">
          {date} · {paper.sources_ok} of {paper.sources_total} sources · {paper.sections_present.length} sections
        </p>
      </div>
      {lead && (
        <div>
          <p className="num text-[11px] font-semibold uppercase tracking-[0.08em] text-signature">
            {SECTION_LABEL[lead] ?? lead}
            {n > 0 && ` · quoted by ${n} ${n === 1 ? 'reader' : 'readers'}`}
          </p>
          <p className="mt-2 font-display text-2xl font-semibold leading-tight text-ink sm:text-3xl">
            {sectionLayout(paper.digest[lead] ?? '', paper.headlines?.[lead]).headline.replace(/\*\*/g, '')}
          </p>
        </div>
      )}
      {front.length > 0 && (
        <ul className="grid gap-x-6 gap-y-2 border-t border-line pt-4 sm:grid-cols-2">
          {front.map((f, i) => (
            <li key={i} className="font-display text-[15px] leading-snug text-ink-dim">
              {f.headline}
            </li>
          ))}
        </ul>
      )}
      <Link
        to={href('/newspaper', { date })}
        className="inline-flex min-h-11 items-center gap-2 self-start rounded-full bg-ink px-5 text-sm font-semibold text-paper hover:bg-terracotta"
      >
        {date < MORNING_PAPER_SINCE ? 'Read the briefing they read' : 'Read the paper they read'}
        <ChevronRight size={16} />
      </Link>
    </div>
  )
}

/* ---------- what they said ---------- */

function KindBadge({ m }: { m: Message }) {
  const tone = m.kind === 'post' ? 'accent' : m.kind === 'dm' ? 'neutral' : 'signature'
  return (
    <Badge tone={tone}>
      {m.kind}
      {m.kind !== 'post' && m.to ? ` → ${m.to}` : ''}
    </Badge>
  )
}

function Feed({ messages, archetypeOf }: { messages: Message[]; archetypeOf: Map<string, string> }) {
  const { href } = usePopulation()
  if (messages.length === 0) {
    return (
      <p className="panel px-5 py-4 text-sm text-ink-dim">
        No messages are stored for this day. This population did not talk; the people decided alone.
      </p>
    )
  }
  const rounds: MessageRound[] = ['A', 'B', 'evening']
  return (
    <div className="space-y-4">
      {rounds.map((round) => {
        const rows = messages.filter((m) => m.round === round)
        if (rows.length === 0) return null
        const speakers = new Set(rows.map((m) => m.from)).size
        return (
          <details key={round} open className="panel">
            <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-3 px-5 py-3.5">
              <span className="text-sm font-medium text-ink">{MESSAGE_ROUND_LABEL[round]}</span>
              <span className="num text-[10px] uppercase tracking-wider text-ink-faint">
                {rows.length} {rows.length === 1 ? 'message' : 'messages'} · {speakers} {speakers === 1 ? 'person' : 'people'}
              </span>
            </summary>
            <ol className="border-t border-line/60">
              {rows.map((m, i) => (
                <li key={`${m.from}-${i}`} className="flex flex-col gap-2 border-b border-line/40 px-5 py-3 last:border-0 sm:flex-row sm:gap-5">
                  <div className="num flex shrink-0 flex-wrap items-center gap-x-2 gap-y-1 text-xs sm:w-60">
                    <Link to={href('/population') + `#${m.from}`} className="font-bold text-ink underline decoration-line underline-offset-4 hover:decoration-ink">
                      {m.from}
                    </Link>
                    <span className="text-[11px] text-ink-faint">{archetypeLabel(archetypeOf.get(m.from) ?? '')}</span>
                    <KindBadge m={m} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm leading-relaxed text-ink">{m.text}</p>
                    {!m.grounded && (
                      <p className="num mt-1 text-[10px] uppercase tracking-wider text-warn">not grounded · the validator could not place its quotes</p>
                    )}
                  </div>
                </li>
              ))}
            </ol>
          </details>
        )
      })}
    </div>
  )
}

/* ---------- the people ---------- */

function judgementCell(p: PersonDay, value: string | null): string {
  if (p.asleep) return 'asleep'
  if (p.order_source === 'reflex' || p.order_source === 'schedule') return ORDER_SOURCE_LABEL[p.order_source]
  return value ?? NO_JUDGEMENT
}

function ReadCell({ p }: { p: PersonDay }) {
  const text = judgementCell(p, p.read)
  const tone = p.read === 'bullish' ? 'text-bullish' : p.read === 'bearish' ? 'text-bearish' : 'text-ink-dim'
  return <span className={`num text-xs ${p.read ? tone : 'text-ink-faint'}`}>{text}</span>
}

function PersonRows({
  p,
  tools,
  isOpen,
  onToggle,
  cols,
}: {
  p: PersonDay
  tools: ToolCall[]
  isOpen: boolean
  onToggle: () => void
  cols: number
}) {
  const judgement = p.prompt_version === '019' && p.order_source === 'decision' && !p.asleep
  const why = p.asleep
    ? 'Asleep: did not look today, stored as HOLD, no model call.'
    : p.order_source === 'reflex' || p.order_source === 'schedule'
      ? `A ${ORDER_SOURCE_LABEL[p.order_source]} order (${p.trigger}) placed by code before any model call.`
      : p.prompt_version === '019'
        ? null
        : `Checklist decision (prompt ${p.prompt_version}): the rule named was ${p.trigger}. No judgement keys are stored for this population.`
  return (
    <>
      <tr className={`border-b border-line/50 ${p.asleep ? 'opacity-60' : ''}`}>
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
        <td className="px-3 py-2.5 text-ink-dim">
          {archetypeLabel(p.archetype)}
          {p.subtype ? <span className="num block text-[10px] text-ink-faint">{titleCase(p.subtype)}</span> : null}
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-dim">
          {p.order_source === 'decision' && p.prompt_version !== '019' ? 'checklist' : (ORDER_SOURCE_LABEL[p.order_source] ?? p.order_source)}
          {p.order_source === 'reflex' || p.order_source === 'schedule' ? (
            <span className="block text-[10px] text-ink-faint">{p.trigger}</span>
          ) : null}
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.round ?? (p.asleep ? '—' : NO_JUDGEMENT)}</td>
        <td className="px-3 py-2.5">
          <ActionBadge action={p.action} fallback={p.fallback} />
        </td>
        <td className="px-3 py-2.5">
          <ReadCell p={p} />
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-dim">{judgementCell(p, p.conviction)}</td>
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
          <td colSpan={cols} className="px-4 py-4">
            <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
              <div className="min-w-0 space-y-4">
                {p.journal ? (
                  <p className="text-sm italic leading-relaxed text-ink">“{p.journal}”</p>
                ) : (
                  <p className="text-sm text-ink-dim">no journal line stored</p>
                )}
                {why && <p className="num text-[11px] leading-relaxed text-ink-dim">{why}</p>}
                {judgement && (
                  <div className="space-y-3">
                    <div className="num flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-ink-dim">
                      <span>
                        read <strong className="text-ink">{p.read ?? NO_JUDGEMENT}</strong>
                      </span>
                      <span>
                        conviction <strong className="text-ink">{p.conviction ?? NO_JUDGEMENT}</strong>
                      </span>
                      <span>
                        grounding{' '}
                        <strong className={p.grounding_ok === false ? 'text-warn' : 'text-ink'}>
                          {p.grounding_ok === null ? NO_JUDGEMENT : p.grounding_ok ? 'accepted' : 'rejected → flagged hold'}
                        </strong>
                      </span>
                      <span>
                        round <strong className="text-ink">{p.round ?? NO_JUDGEMENT}</strong>
                      </span>
                    </div>
                    {p.read_note && <p className="text-sm leading-relaxed text-ink-dim">{p.read_note}</p>}
                    <div>
                      <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">evidence · {p.evidence.length}</p>
                      {p.evidence.length === 0 ? (
                        <p className="mt-1 text-sm text-ink-dim">none named</p>
                      ) : (
                        <ul className="mt-2 space-y-2">
                          {p.evidence.map((e, i) => (
                            <li key={i} className="border-l border-line pl-3 text-sm leading-relaxed">
                              {e.quote && <span className="italic text-ink">“{e.quote}”</span>}
                              {e.value !== null && (
                                <span className="num text-ink">
                                  {e.quote ? ' · ' : ''}
                                  {num(e.value, 2)}
                                </span>
                              )}
                              <span className="num block text-[10px] uppercase tracking-wider text-ink-faint">
                                {e.source ?? 'source n/a'}
                              </span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                )}
                <p className="num text-[11px] leading-relaxed text-ink-faint">
                  requested {pct(p.requested_pct, 1)} · executed {pct(p.executed_pct, 1)}
                  {p.confidence !== null ? ` · confidence ${num(p.confidence, 2)}` : ''} · realized P&L{' '}
                  {usdSigned(p.realized_pnl_usd)} · drawdown {pct(p.drawdown_pct)}
                  {p.deposit_usd > 0 ? ` · deposit ${usd(p.deposit_usd)} (not flow)` : ''} · latency{' '}
                  {num(p.latency_s, 1)}s · cost ${num(p.cost_usd, 4)}
                  {p.fallback ? ` · fallback: ${p.fallback_reason || 'reason not stored'}` : ''}
                </p>
              </div>

              <div className="space-y-4">
                <div>
                  <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">standing orders</p>
                  {p.standing_orders.length === 0 ? (
                    <p className="mt-1 text-sm text-ink-dim">none</p>
                  ) : (
                    <ul className="num mt-1 space-y-1 text-xs text-ink-dim">
                      {p.standing_orders.map((o, i) => (
                        <li key={i}>
                          {o.kind === 'stop' ? 'stop' : 'target'} at {pctSigned(o.pct, 0)} → sell {pct(o.sell_pct, 0)}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">
                    tool calls · {p.n_tool_calls}
                  </p>
                  {tools.length === 0 ? (
                    <p className="mt-1 text-sm text-ink-dim">{p.n_tool_calls === 0 ? 'none' : 'details not available'}</p>
                  ) : (
                    <ul className="num mt-1 space-y-1.5 text-xs text-ink-dim">
                      {tools.map((t, i) => (
                        <li key={i}>
                          <span className="font-bold text-ink">{t.tool}</span>
                          {typeof t.arguments.query === 'string' ? ` · “${t.arguments.query}”` : ''}
                          {t.ok ? '' : ' · failed'}
                          {t.n_results !== null ? ` · ${t.n_results} results` : ''}
                          {t.n_dropped_after_close ? ` · ${t.n_dropped_after_close} dropped (after the close)` : ''}
                        </li>
                      ))}
                    </ul>
                  )}
                  <p className="num mt-1 text-[10px] text-ink-faint">result text is not served; only the call is</p>
                </div>
                {p.rule_trigger !== null && (
                  <div>
                    <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">checklist audit</p>
                    <p className="num mt-1 text-xs text-ink-dim">
                      the old rule table would fire <strong className="text-ink">{p.rule_trigger}</strong> ·{' '}
                      {p.rule_match === null ? 'not compared' : p.rule_match ? 'same order' : 'different order'}
                    </p>
                  </div>
                )}
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

function PeopleTable({ people, toolsByCode }: { people: PersonDay[]; toolsByCode: Map<string, ToolCall[]> }) {
  const [open, setOpen] = useState<Set<string>>(() => new Set())
  const toggle = (code: string) =>
    setOpen((prev) => {
      const next = new Set(prev)
      if (next.has(code)) next.delete(code)
      else next.add(code)
      return next
    })
  const HEAD = ['person', 'archetype', 'source', 'round', 'action', 'read', 'conviction', 'order', 'equity', 'P&L', 'mood']
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[1040px] text-left text-sm">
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
          {people.map((p) => (
            <PersonRows
              key={p.code}
              p={p}
              tools={toolsByCode.get(p.code) ?? []}
              isOpen={open.has(p.code)}
              onToggle={() => toggle(p.code)}
              cols={HEAD.length}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}

/* ---------- the page ---------- */

export function Today() {
  usePageMeta("Today's run", 'One day of the KZAI population in the Bitcoin arena: what they read, what they said on their feed, what each one did and why.')
  const [params, setParams] = useSearchParams()
  const { requested, withPop } = usePopulation()
  const record = useApi<CrowdRecord>(withPop(`/crowd/record/${SYMBOL}`))
  const dates = useMemo(
    () => (record.status === 'ok' ? record.data.equity.dates : []),
    [record],
  )
  const requestedDate = params.get('date')
  const selected = requestedDate ?? (dates.length > 0 ? dates[dates.length - 1] : null)
  const day = useApi<CrowdDay>(selected ? withPop(`/crowd/days/${SYMBOL}/${selected}`) : null)

  const setDate = (d: string) => setParams(requested ? { date: d, population: requested } : { date: d })

  return (
    <>
      <PageHeader
        eyebrow={`Today · BTC arena · published after the ${PIPELINE_TIME}`}
        title="One day of the crowd."
        lede="Who looked and who slept, what they read, what they said to each other on their feed, and what each of them did and why. Then what the ledger filled and the analyst note that explains those numbers without changing them. Every figure is the stored run."
      />

      <Section>
        <div className="flex flex-wrap items-end justify-between gap-5">
          {record.status === 'ok' && dates.length > 0 && selected ? (
            <DatePicker dates={dates} selected={selected} onChange={setDate} />
          ) : record.status === 'error' ? (
            <ErrorNote
              what="the list of stored days"
              detail={record.httpStatus === 404 && requested ? `${record.detail} — population ${requested} has no stored day yet` : record.detail}
              httpStatus={record.httpStatus}
            />
          ) : record.status === 'ok' ? (
            <p className="text-sm text-ink-dim">No day has been stored yet for this population. The record starts with the first one.</p>
          ) : (
            <Loading lines={1} className="w-72" />
          )}
          {record.status === 'ok' && (
            <PopulationBadge requested={requested} resetTo="/today" />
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
  const { withPop } = usePopulation()
  const r = day.run
  const verdictTone = r.verdict === 'bullish' ? 'bullish' : r.verdict === 'bearish' ? 'bearish' : 'dim'
  const archetypeOf = useMemo(() => new Map(day.people.map((p) => [p.code, p.archetype])), [day.people])
  const anyToolCalls = day.people.some((p) => p.n_tool_calls > 0)
  // One call for the whole day; a 404 means the population stores no tool calls.
  const toolCalls = useApi<ToolCalls>(anyToolCalls ? withPop(`/crowd/tool-calls/${SYMBOL}/${date}`) : null)
  const toolsByCode = useMemo(() => {
    const m = new Map<string, ToolCall[]>()
    if (toolCalls.status !== 'ok') return m
    for (const t of toolCalls.data.tool_calls) m.set(t.code, [...(m.get(t.code) ?? []), t])
    return m
  }, [toolCalls])
  const nSearches = toolCalls.status === 'ok' ? toolCalls.data.tool_calls.filter((t) => t.tool === 'web_search').length : null
  const spoke = new Set(day.messages.map((m) => m.from)).size
  const isJudgement = day.people.some((p) => p.prompt_version === '019')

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
            <Stat label="verdict" value={r.verdict} tone={verdictTone} sub={`margin ±${ratioPct(r.verdict_margin, 0)} of equity · arithmetic over filled orders`} />
            <Stat
              label="net flow · share of equity"
              value={ratioPctSigned(r.flow_ratio)}
              sub={`${usdSigned(r.net_flow_usd)} on ${usd(r.crowd_equity_usd)} of equity`}
              tone={r.flow_ratio > 0 ? 'bullish' : r.flow_ratio < 0 ? 'bearish' : 'dim'}
            />
            <Stat
              label={r.heads_asleep > 0 ? 'heads · buy / sell / hold / asleep' : 'heads · buy / sell / hold'}
              value={
                r.heads_asleep > 0
                  ? `${r.heads_buy} / ${r.heads_sell} / ${r.heads_hold - r.heads_asleep} / ${r.heads_asleep}`
                  : `${r.heads_buy} / ${r.heads_sell} / ${r.heads_hold}`
              }
              sub={`of ${r.n_personas} people · ${ofN(r.n_fallback, r.n_personas)} fallbacks${r.heads_asleep > 0 ? ' · asleep is counted in hold' : ''}`}
            />
            <Stat label="crowd-implied move" value={pctSigned(r.crowd_implied_move_pct)} sub="what the net flow implies at the stored impact coefficient" size="md" />
          </div>

          {/* belief beside the verdict */}
          <div className="mt-5 grid gap-4 lg:grid-cols-2">
            <div className="border border-line/70 bg-panel-2/40 p-5">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">what they said · belief</p>
                <p className="text-[11px] italic text-signature">opinion, not money · never counted in the verdict</p>
              </div>
              {day.belief_line ? (
                <>
                  <p className="mt-2 text-sm leading-relaxed text-ink">{day.belief_line}</p>
                  <p className="num mt-2 text-[11px] text-ink-dim">
                    belief balance {numSigned(r.belief_balance, 2)} · pent-up buy {usd(r.pent_up_buy_usd)} · pent-up sell{' '}
                    {usd(r.pent_up_sell_usd)}
                  </p>
                </>
              ) : (
                <p className="mt-2 text-sm text-ink-dim">
                  No belief read is stored for this population: its people answered a checklist, not a question.
                </p>
              )}
            </div>
            <div className="border border-line/70 bg-panel-2/40 p-5">
              <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">checklist audit · rule table {day.rule_check?.rule_version ?? 'n/a'}</p>
              {day.rule_check ? (
                <>
                  <p className="mt-2 text-sm leading-relaxed text-ink">{day.rule_check.summary ?? 'summary n/a'}</p>
                  <p className="num mt-2 text-[11px] text-ink-dim">
                    same order {ofN(day.rule_check.n_match, day.rule_check.n_evaluated)}
                    {day.rule_check.match_share !== null ? ` (${ratioPct(day.rule_check.match_share, 0)})` : ''} · rule trades{' '}
                    {day.rule_check.n_rule_trades} · judgement trades {day.rule_check.n_llm_trades} · could buy {day.rule_check.n_can_buy} · could sell{' '}
                    {day.rule_check.n_can_sell}
                  </p>
                </>
              ) : (
                <p className="mt-2 text-sm text-ink-dim">
                  {isJudgement ? 'No audit stored for this day.' : 'This population is the rule table; there is nothing to compare it against.'}
                </p>
              )}
            </div>
          </div>
          {day.n_runs_stored > 1 && (
            <Caption>this day was run {day.n_runs_stored} times — the newest run is shown; the others stay in the record</Caption>
          )}
        </div>
      </Reveal>

      <DayStory date={date} />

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
              <Row label="deposits · not flow">{usd(r.deposits_usd)}</Row>
              <Row label="fee">{r.payload.fee_bps !== undefined ? `${r.payload.fee_bps} bps` : 'n/a'}</Row>
            </div>
          </div>
          <div className="panel p-5">
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">who moved</p>
            <div className="mt-2">
              <Row label="headcount herding">{num(r.headcount_herding, 3)}</Row>
              <Row label="capital herding">{num(r.capital_herding, 3)}</Row>
              <Row label="model calls">{ofN(r.n_called, r.n_personas)}</Row>
              <Row label="reflex orders · code">{r.n_reflex_orders}</Row>
              <Row label="asleep">{ofN(r.heads_asleep, r.n_personas)}</Row>
              <Row label="fallbacks">{ofN(r.n_fallback, r.n_personas)}</Row>
            </div>
            <p className="mt-4 text-xs leading-relaxed text-ink-faint">
              n/a means unmeasured: alignment of a crowd that did not trade is not zero.
            </p>
          </div>
          <div className="panel p-5">
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">market-maker book</p>
            <div className="mt-2">
              <Row label="inventory">{coins(r.market_maker.inventory_units, r.symbol, 4)}</Row>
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

      {/* what they said */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">What they said</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-dim">
          Round A is the early movers posting first; Round B is everyone else awake, reading them and replying the
          same day; the evening round is the groups writing tomorrow’s feed. Words are published beside the money and
          never counted as money.
          {day.messages.length > 0 ? ` ${day.messages.length} messages from ${spoke} people today.` : ''}
        </p>
        <div className="mt-5">
          <Feed messages={day.messages} archetypeOf={archetypeOf} />
        </div>
      </Reveal>

      {/* people */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">The {day.people.length} people</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-dim">
          One row per person: where the order came from (a judgement, a reflex they set, a schedule, or asleep), the
          round they decided in, how they read the day and with what conviction, and the wallet after the fill. Click a
          code for the journal line, the evidence the validator checked, their standing orders and their tool calls.
          {nSearches !== null ? ` ${toolCalls.status === 'ok' ? toolCalls.data.tool_calls.length : 0} tool calls today, ${nSearches} of them web searches.` : ''}
        </p>
        {toolCalls.status === 'error' && toolCalls.httpStatus !== 404 && (
          <ErrorNote what="the day's tool calls" detail={toolCalls.detail} httpStatus={toolCalls.httpStatus} className="mt-4" />
        )}
        <div className="mt-5">
          <PeopleTable people={day.people} toolsByCode={toolsByCode} />
        </div>
        <Caption>
          n/a in a judgement column means no judgement is stored for that row — a checklist population, a reflex order
          or a person asleep — never a neutral one.
        </Caption>
      </Reveal>

      {/* payoff matrix */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">Payoff matrix · trap side {TRAP_LABEL[r.trap_side]}</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-dim">
          What the crowd’s own stops would force at each shock, computed from the wallets after today’s fills. The
          exposed side is the one carrying more forced flow.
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
          The paper written on {date}. Since 9 November it is a global edition shared by every coin plus the coin’s own desk; older days keep their six sections. Each person read only their own sections at their own depth. The whole edition, with who read each section and their notes in the margin, is on its own page.
        </p>
        <div className="mt-5">
          <WhatTheyRead date={date} day={day} />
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
      </Reveal>
    </div>
  )
}
