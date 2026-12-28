import { useMemo, useState } from 'react'
import { useCoin } from '../hooks/useCoin'
import { CoinMark } from '../components/layout/CoinMenu'
import { ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Channels } from '../components/today/Channels'
import { DayStepper, DecisionTrail, PersonHeader } from '../components/today/DecisionTrail'
import { DayLine } from '../components/today/DayLine'
import { VerdictSource } from '../components/today/VerdictSource'
import { WhoTraded } from '../components/today/WhoTraded'
import { ApiBoundary, Caption, ErrorNote, Loading } from '../components/ui/DataState'
import { PopulationBadge } from '../components/ui/PopulationBadge'
import { Reveal } from '../components/ui/Reveal'
import { Row } from '../components/ui/Stat'
import { ActionBadge } from '../components/ui/VerdictBadge'
import { METRICS } from '../data/metrics'
import { archetypeLabel, archetypeOfCode } from '../data/personalities'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import { usePopulation } from '../hooks/usePopulation'
import type { CrowdDay, CrowdRecord, Newspaper, PersonDay, ToolCall, ToolCalls } from '../lib/api'
import { MORNING_PAPER_SINCE, ORDER_SOURCE_LABEL, PIPELINE_TIME, SECTION_LABEL, SENTIMENT_KEYS, paperSections } from '../lib/api'
import { citationsBySection, frontPageItems, quoters, sectionLayout } from '../lib/newspaper'
import { SealedLine } from '../components/record/Sealed'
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
        className="border border-hair p-2 text-ink-soft transition-colors hover:border-ink hover:text-ink disabled:opacity-40"
      >
        <ChevronLeft size={16} />
      </button>
      <label className="num text-[11px] uppercase tracking-wider text-ink-faint">
        stored day
        <select
          value={selected}
          onChange={(e) => onChange(e.target.value)}
          className="num ml-3 border border-hair bg-panel px-3 py-2 text-sm text-ink"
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
        className="border border-hair p-2 text-ink-soft transition-colors hover:border-ink hover:text-ink disabled:opacity-40"
      >
        <ChevronRight size={16} />
      </button>
      <span className="num text-[11px] text-ink-faint">{dates.length} stored days</span>
    </div>
  )
}

function WhatTheyRead({ date, day }: { date: string; day: CrowdDay }) {
  const SYMBOL = useCoin().symbol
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
          <p className="font-display text-3xl font-light leading-none sm:text-4xl">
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
          <p className="mt-2 font-display text-2xl font-light leading-tight text-ink sm:text-3xl">
            {sectionLayout(paper.digest[lead] ?? '', paper.headlines?.[lead]).headline.replace(/\*\*/g, '')}
          </p>
        </div>
      )}
      {front.length > 0 && (
        <ul className="grid gap-x-6 gap-y-2 border-t border-hair pt-4 sm:grid-cols-2">
          {front.map((f, i) => (
            <li key={i} className="font-display text-[15px] leading-snug text-ink-soft">
              {f.headline}
            </li>
          ))}
        </ul>
      )}
      <Link
        to={href('/newspaper', { date })}
        className="inline-flex min-h-11 items-center gap-2 label-caps self-start bg-ink px-5 text-paper hover:bg-sea"
      >
        {date < MORNING_PAPER_SINCE ? 'Read the briefing they read' : 'Read the paper they read'}
        <ChevronRight size={16} />
      </Link>
    </div>
  )
}

/* ---------- what they said ---------- */

/* ---------- the people ---------- */

const isJudgement = (p: PersonDay) => p.prompt_version === '019' || p.prompt_version === '020'

function judgementCell(p: PersonDay, value: string | null): string {
  if (p.asleep) return 'asleep'
  if (p.order_source === 'reflex' || p.order_source === 'schedule') return ORDER_SOURCE_LABEL[p.order_source]
  return value ?? NO_JUDGEMENT
}

/** `unclear` covers flat and unsure on older days; since `020` each answer is named. */
const TOMORROW_LABEL: Record<string, string> = { flat: 'flat', unsure: 'unsure', not_my_horizon: 'no view' }

function readLabel(p: PersonDay): string | null {
  if (p.prompt_version !== '020' || p.fallback || p.read === 'bullish' || p.read === 'bearish') return p.read
  return TOMORROW_LABEL[p.outlook_tomorrow ?? ''] ?? 'no answer'
}

function ReadCell({ p }: { p: PersonDay }) {
  const text = judgementCell(p, readLabel(p))
  const tone = p.read === 'bullish' ? 'text-bullish' : p.read === 'bearish' ? 'text-bearish' : 'text-ink-soft'
  return <span className={`num text-xs ${p.read ? tone : 'text-ink-faint'}`}>{text}</span>
}

function PersonRows({
  p,
  tools,
  isOpen,
  onToggle,
  cols,
  followTo,
}: {
  p: PersonDay
  tools: ToolCall[]
  isOpen: boolean
  onToggle: () => void
  cols: number
  /** This person's own view on the same day. */
  followTo: string
}) {
  const judgement = isJudgement(p) && p.order_source === 'decision' && !p.asleep
  const why = p.asleep
    ? 'Asleep: did not look today, stored as HOLD, no model call.'
    : p.order_source === 'reflex' || p.order_source === 'schedule'
      ? `A ${ORDER_SOURCE_LABEL[p.order_source]} order (${p.trigger}) placed by code before any model call.`
      : isJudgement(p)
        ? null
        : `Checklist decision (prompt ${p.prompt_version}): the rule named was ${p.trigger}. No judgement keys are stored for this population.`
  return (
    <>
      <tr className={`border-b border-hair/50 ${p.asleep ? 'opacity-60' : ''}`}>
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
        <td className="px-3 py-2.5 text-ink-soft">
          {archetypeLabel(p.archetype)}
          {p.subtype ? <span className="num block text-[10px] text-ink-faint">{titleCase(p.subtype)}</span> : null}
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-soft">
          {p.order_source === 'decision' && !isJudgement(p) ? 'checklist' : (ORDER_SOURCE_LABEL[p.order_source] ?? p.order_source)}
          {p.order_source === 'reflex' || p.order_source === 'schedule' ? (
            <span className="block text-[10px] text-ink-faint">{p.trigger}</span>
          ) : null}
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-soft">{p.round ?? (p.asleep ? '—' : NO_JUDGEMENT)}</td>
        <td className="px-3 py-2.5">
          <ActionBadge action={p.action} fallback={p.fallback} />
        </td>
        <td className="px-3 py-2.5">
          <ReadCell p={p} />
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-soft">{judgementCell(p, p.conviction)}</td>
        <td className={`num px-3 py-2.5 ${p.order_usd > 0 ? 'text-bullish' : p.order_usd < 0 ? 'text-bearish' : 'text-ink-soft'}`}>
          {usdSigned(p.order_usd)}
          {p.capped && <span className="ml-1 text-[10px] uppercase text-warn">capped</span>}
        </td>
        <td className="num px-3 py-2.5 text-ink">{usd(p.equity_usd)}</td>
        <td className={`num px-3 py-2.5 ${p.pnl_pct === null ? 'text-ink-soft' : p.pnl_pct >= 0 ? 'text-bullish' : 'text-bearish'}`}>
          {pctSigned(p.pnl_pct)}
        </td>
        <td className="num px-3 py-2.5 text-xs text-ink-soft">{p.mood}</td>
      </tr>
      {isOpen && (
        <tr className="border-b border-hair/50 bg-panel-2/50">
          <td colSpan={cols} className="px-4 py-4">
            <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
              <div className="min-w-0 space-y-4">
                {p.journal ? (
                  <p className="text-sm italic leading-relaxed text-ink">“{p.journal}”</p>
                ) : (
                  <p className="text-sm text-ink-soft">no journal line stored</p>
                )}
                <Link to={followTo} className="inline-block text-sm font-semibold text-sea underline underline-offset-4 hover:text-ink">
                  Follow {p.code} day by day
                </Link>
                {why && <p className="num text-[11px] leading-relaxed text-ink-soft">{why}</p>}
                {judgement && (
                  <div className="space-y-3">
                    <div className="num flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-ink-soft">
                      <span>
                        read <strong className="text-ink">{readLabel(p) ?? NO_JUDGEMENT}</strong>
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
                    {p.read_note && <p className="text-sm leading-relaxed text-ink-soft">{p.read_note}</p>}
                    <div>
                      <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">evidence · {p.evidence.length}</p>
                      {p.evidence.length === 0 ? (
                        <p className="mt-1 text-sm text-ink-soft">none named</p>
                      ) : (
                        <ul className="mt-2 space-y-2">
                          {p.evidence.map((e, i) => (
                            <li key={i} className="border-l border-hair pl-3 text-sm leading-relaxed">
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
                    <p className="mt-1 text-sm text-ink-soft">none</p>
                  ) : (
                    <ul className="num mt-1 space-y-1 text-xs text-ink-soft">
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
                    <p className="mt-1 text-sm text-ink-soft">{p.n_tool_calls === 0 ? 'none' : 'details not available'}</p>
                  ) : (
                    <ul className="num mt-1 space-y-1.5 text-xs text-ink-soft">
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
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

function PeopleTable({ people, toolsByCode, date }: { people: PersonDay[]; toolsByCode: Map<string, ToolCall[]>; date: string }) {
  const { href } = usePopulation()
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
          <tr className="border-b border-hair text-ink-faint">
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
              followTo={href('/today', { date, person: p.code })}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}

/* ---------- the page ---------- */

/** `2026-12-19T00:18:48.479124` (UTC, as stored) → `19 Dec 2026, 00:18 UTC`. */
function utcStamp(iso: string): string {
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`)
  if (Number.isNaN(d.getTime())) return iso
  const day = d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
  return `${day}, ${d.toISOString().slice(11, 16)} UTC`
}

export function Today() {
  const coin = useCoin()
  const SYMBOL = coin.symbol
  usePageMeta("Today's run", 'One day of the KZAI population in one arena (Bitcoin, Ethereum or Starknet): what they read, what they said on their feed, what each one did and why.')
  const [params, setParams] = useSearchParams()
  const { requested, withPop, href } = usePopulation()
  const record = useApi<CrowdRecord>(withPop(`/crowd/record/${SYMBOL}`))
  const dates = useMemo(
    () => (record.status === 'ok' ? record.data.equity.dates : []),
    [record],
  )
  const requestedDate = params.get('date')
  const selected = requestedDate ?? (dates.length > 0 ? dates[dates.length - 1] : null)
  const day = useApi<CrowdDay>(selected ? withPop(`/crowd/days/${SYMBOL}/${selected}`) : null)

  // Everything else in the address (coin, population, person) stays.
  const setParam = (name: 'date' | 'person', value: string) =>
    setParams((now) => {
      const next = new URLSearchParams(now)
      next.set(name, value)
      return next
    })
  const setDate = (d: string) => setParam('date', d)

  const person = params.get('person')
  if (person) {
    return (
      <Section className="!pt-6 sm:!pt-12">
        <PersonHeader
          code={person}
          people={day.status === 'ok' ? day.data.people : []}
          archetype={archetypeOfCode(person)}
          coin={coin.name}
          backTo={href('/today', selected ? { date: selected } : {})}
          onChange={(code) => setParam('person', code)}
        />
        <div className="mt-6">
          {selected && <DayStepper dates={dates} selected={selected} onChange={setDate} />}
          {record.status === 'error' && <ErrorNote what="the list of stored days" detail={record.detail} httpStatus={record.httpStatus} />}
        </div>
        {requested && (
          <div className="mt-4">
            <PopulationBadge requested={requested} resetTo="/today" />
          </div>
        )}
        <div className="mt-7">
          <ApiBoundary state={day} what={selected ? `the run for ${selected}` : 'the run'} lines={8}>
            {(d) => <DecisionTrail day={d} code={person} date={selected ?? d.run.simulation_date} />}
          </ApiBoundary>
        </div>
      </Section>
    )
  }

  return (
    <>
      <PageHeader
        eyebrow={<><CoinMark coin={coin} size={18} />{`Today · ${coin.name} arena · published after the ${PIPELINE_TIME}`}</>}
        title="One day of the crowd."
        lede="Who looked and who slept, what they read, what they said to each other on their feed, and what each of them did and why. Then what the ledger filled. Every figure is the stored run."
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
            <p className="text-sm text-ink-soft">No day has been stored yet for this population. The record starts with the first one.</p>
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
  const SYMBOL = useCoin().symbol
  const { withPop } = usePopulation()
  const r = day.run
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

  return (
    <div className="space-y-16">
      {/* the day in one line */}
      <Reveal>
        <DayLine day={day} />
        <div className="mt-4">
          <SealedLine date={date} />
        </div>
        {day.n_runs_stored > 1 && (
          <Caption>this day was run {day.n_runs_stored} times — the newest run is shown; the others stay in the record</Caption>
        )}
      </Reveal>

      {/* what they said */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">What they said</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-soft">
          Round A is the early movers posting first; Round B is everyone else awake, reading them and replying the
          same day; after the close the groups write tomorrow’s feed. Words are published beside the money and
          never counted as money.
          {day.messages.length > 0 ? ` ${day.messages.length} messages from ${spoke} people today.` : ''}
        </p>
        <div className="mt-5">
          <Channels messages={day.messages} archetypeOf={archetypeOf} />
        </div>
      </Reveal>

      {/* who traded, then everyone */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">Who traded</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-soft">
          Everyone who bought or sold today, grouped by why: their own judgement, a rule they set beforehand, or a
          schedule. The note under each is their own stored reason.
        </p>
        <div className="mt-5">
          <WhoTraded people={day.people} date={date} />
        </div>
        <details className="group mt-6 overflow-hidden rounded-none border-[1.5px] border-ink">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 bg-panel-2 px-5 py-3.5 text-[15px] font-semibold text-ink">
            <span>All {day.people.length} people · read, conviction, evidence, tool calls</span>
            <ChevronDown size={18} aria-hidden className="shrink-0 transition-transform group-open:rotate-180" />
          </summary>
          <div className="border-t border-hair bg-bg p-4 sm:p-5">
            <p className="max-w-3xl text-sm leading-relaxed text-ink-soft">
              One row per person: where the order came from (a judgement, a reflex they set, a schedule, or asleep), the
              round they decided in, how they read the day and with what conviction, and the wallet after the fill. Click a
              code for the journal line, the evidence the validator checked, their standing orders and their tool calls.
              {nSearches !== null ? ` ${toolCalls.status === 'ok' ? toolCalls.data.tool_calls.length : 0} tool calls today, ${nSearches} of them web searches.` : ''}
            </p>
            {toolCalls.status === 'error' && toolCalls.httpStatus !== 404 && (
              <ErrorNote what="the day's tool calls" detail={toolCalls.detail} httpStatus={toolCalls.httpStatus} className="mt-4" />
            )}
            <div className="mt-5">
              <PeopleTable people={day.people} toolsByCode={toolsByCode} date={date} />
            </div>
            <Caption>
              n/a in a judgement column means no judgement is stored for that row — a checklist population, a reflex order
              or a person asleep — never a neutral one.
            </Caption>
          </div>
        </details>
      </Reveal>

      {/* the numbers */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">What the ledger filled</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-soft">
          Bought {usd(r.buy_usd)}, sold {usd(r.sell_usd)}: net flow {usdSigned(r.net_flow_usd)}, {ratioPctSigned(r.flow_ratio)} of equity
          against a margin of ±{ratioPct(r.verdict_margin, 0)}, so the verdict is {r.verdict}. What the crowd believed is never counted in it.
        </p>
        {day.flow_split && (
          <div className="mt-5">
            <VerdictSource split={day.flow_split} />
          </div>
        )}
        <details className="group mt-5 overflow-hidden rounded-none border-[1.5px] border-ink">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 bg-panel-2 px-5 py-3.5 text-[15px] font-semibold text-ink">
            <span>
              The ledger · flows, who moved, the market maker’s book <span className="font-normal text-ink-soft">· every figure</span>
            </span>
            <ChevronDown size={18} aria-hidden className="shrink-0 transition-transform group-open:rotate-180" />
          </summary>
        <div className="grid gap-5 border-t border-hair bg-bg p-4 sm:p-5 lg:grid-cols-3">
          <div className="panel p-5">
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">flows</p>
            <div className="mt-2">
              <Row label="bought">{usd(r.buy_usd)}</Row>
              <Row label="sold">{usd(r.sell_usd)}</Row>
              <Row label="net flow">{usdSigned(r.net_flow_usd)}</Row>
              <Row label="net flow · share of equity">{ratioPctSigned(r.flow_ratio)}</Row>
              <Row label="gross flow">{usd(r.gross_flow_usd)}</Row>
              <Row label="activity · gross ÷ equity">{ratioPct(r.activity_ratio)}</Row>
              <Row label="deposits · not flow">{usd(r.deposits_usd)}</Row>
              <Row label="fee">{r.payload.fee_bps !== undefined ? `${r.payload.fee_bps} bps` : 'n/a'}</Row>
            </div>
          </div>
          <div className="panel p-5">
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">who moved</p>
            <div className="mt-2">
              <Row label={r.heads_asleep > 0 ? 'buy / sell / hold / asleep' : 'buy / sell / hold'}>
                {r.heads_asleep > 0
                  ? `${r.heads_buy} / ${r.heads_sell} / ${r.heads_hold - r.heads_asleep} / ${r.heads_asleep}`
                  : `${r.heads_buy} / ${r.heads_sell} / ${r.heads_hold}`}
              </Row>
              <Row label="headcount herding">{num(r.headcount_herding, 3)}</Row>
              <Row label="capital herding">{num(r.capital_herding, 3)}</Row>
              <Row label="belief balance">{numSigned(r.belief_balance, 2)}</Row>
              <Row label="pent-up buy · sell">{`${usd(r.pent_up_buy_usd)} · ${usd(r.pent_up_sell_usd)}`}</Row>
              <Row label="model calls">{ofN(r.n_called, r.n_personas)}</Row>
              <Row label="reflex orders · code">{r.n_reflex_orders}</Row>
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
        </details>
      </Reveal>

      {/* what they read */}
      <Reveal>
        <h2 className="text-2xl text-ink sm:text-3xl">What they read</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-ink-soft">
          The paper written on {date}. Since 9 November it is a global edition shared by every coin plus the coin’s own desk; older days keep their six sections. Each person read only their own sections at their own depth. The whole edition, with who read each section and their notes in the margin, is on its own page.
        </p>
        <div className="mt-5">
          <WhatTheyRead date={date} day={day} />
        </div>
      </Reveal>

      {/* small print */}
      <Reveal>
        <div className="flex flex-col gap-4 border-t border-hair pt-8">
          <p className="num text-xs text-ink-faint">
            warnings: {r.warnings.length === 0 ? 'none' : r.warnings.join(' · ')} · run cost ${num(r.cost_usd, 4)} · {r.n_called} model calls · generated {r.generated_at ? utcStamp(r.generated_at) : 'n/a'}
          </p>
          <details className="group overflow-hidden rounded-none border-[1.5px] border-ink">
            <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 bg-panel-2 px-5 py-3.5 text-[15px] font-semibold text-ink">
              <span>Reading the numbers · every number on this page, decoded</span>
              <ChevronDown size={18} aria-hidden className="shrink-0 transition-transform group-open:rotate-180" />
            </summary>
            <div className="grid gap-5 border-t border-hair bg-bg p-4 sm:grid-cols-2 sm:p-5">
              {METRICS.map((m) => (
                <article key={m.id} className="panel flex h-full flex-col p-6">
                  <div className="flex items-baseline justify-between gap-3">
                    <h3 className="num text-xs uppercase tracking-[0.16em] text-ink-faint">{m.label}</h3>
                    <span className={`num text-right text-base font-bold ${TONE_TEXT[m.tone]}`}>{m.sample(r)}</span>
                  </div>
                  <p className="mt-4 text-sm leading-relaxed text-ink-soft">{m.plain}</p>
                  <p className="mt-3 flex-1 text-sm leading-relaxed text-ink">
                    <span className="num mr-2 text-[10px] uppercase tracking-wider text-signature">why it matters</span>
                    {m.why}
                  </p>
                </article>
              ))}
            </div>
          </details>
        </div>
      </Reveal>
    </div>
  )
}
