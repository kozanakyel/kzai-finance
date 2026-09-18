import { useMemo, useState } from 'react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { ApiBoundary, Caption } from '../components/ui/DataState'
import { Reveal } from '../components/ui/Reveal'
import { Row } from '../components/ui/Stat'
import { ActionBadge } from '../components/ui/VerdictBadge'
import { ARCHETYPES, ARCHETYPE_BY_ID, archetypeHex, archetypeLabel } from '../data/personalities'
import { SITE } from '../data/site'
import { useApi } from '../hooks/useApi'
import type { People as PeopleOut, Person } from '../lib/api'
import { NEWSPAPER_SECTIONS } from '../lib/api'
import { btc, num, pct, pctSigned, usd, usdSigned } from '../lib/format'

function Th({ children, right = false }: { children: string; right?: boolean }) {
  return (
    <th className={`num px-3 py-3 text-[10px] font-medium uppercase tracking-wider ${right ? 'text-right' : ''}`}>
      {children}
    </th>
  )
}

function Roster({ people }: { people: Person[] }) {
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[980px] text-left text-sm">
        <thead>
          <tr className="border-b border-line text-ink-faint">
            <Th>person</Th>
            <Th>archetype</Th>
            <Th>model</Th>
            <Th right>loss tol.</Th>
            <Th right>patience</Th>
            <Th right>leverage</Th>
            <Th>whale alert</Th>
            <Th>retail chatter</Th>
            <Th right>equity</Th>
            <Th right>P&L</Th>
            <Th>mood</Th>
          </tr>
        </thead>
        <tbody>
          {people.map((p) => (
            <tr key={p.code} className="border-b border-line/50 last:border-0">
              <td className="num px-3 py-2.5 font-bold text-ink">
                <a href={`#${p.code}`} className="underline decoration-line underline-offset-4 hover:decoration-ink">
                  {p.code}
                </a>
              </td>
              <td className="px-3 py-2.5 text-ink-dim">{archetypeLabel(p.archetype)}</td>
              <td className="num px-3 py-2.5 text-xs text-ink-dim">
                {p.model}
                {p.reasoning_effort ? ` · ${p.reasoning_effort}` : ''}
              </td>
              <td className="num px-3 py-2.5 text-right text-ink-dim">{pct(p.loss_tolerance_pct, 1)}</td>
              <td className="num px-3 py-2.5 text-right text-ink-dim">{p.patience_days} d</td>
              <td className="num px-3 py-2.5 text-right text-ink-dim">{num(p.leverage, 1)}×</td>
              <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.sees_whale_alert ? 'yes' : 'no'}</td>
              <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.sees_retail_chatter ? 'yes' : 'no'}</td>
              <td className="num px-3 py-2.5 text-right text-ink">{usd(p.equity_usd)}</td>
              <td className={`num px-3 py-2.5 text-right ${p.pnl_pct === null ? 'text-ink-dim' : p.pnl_pct >= 0 ? 'text-bullish' : 'text-bearish'}`}>
                {pctSigned(p.pnl_pct)}
              </td>
              <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.mood ?? 'n/a'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ReadingMap({ reads }: { reads: Person['reads'] }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {NEWSPAPER_SECTIONS.map((s) => {
        const depth = reads[s.id]
        return (
          <span
            key={s.id}
            className={`num border px-2 py-1 text-[10px] uppercase tracking-wider ${
              depth === 'full'
                ? 'border-ink text-ink'
                : depth === 'headlines'
                  ? 'border-line text-ink-dim'
                  : 'border-line/60 text-ink-faint line-through'
            }`}
            title={depth ? `${s.label}: ${depth}` : `${s.label}: not read`}
          >
            {s.label}
            {depth === 'headlines' ? ' · hl' : ''}
          </span>
        )
      })}
    </div>
  )
}

function PersonCard({ p }: { p: Person }) {
  const a = ARCHETYPE_BY_ID[p.archetype]
  const color = archetypeHex(p.archetype)
  const hasDay = p.as_of !== null && p.equity_usd !== null
  return (
    <article id={p.code} className="panel flex h-full scroll-mt-24 flex-col border-l-2 p-6" style={{ borderLeftColor: color }}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="num text-base font-bold text-ink">{p.code}</h3>
        <Badge tone={a?.tone === 'signature' ? 'signature' : (a?.tone ?? 'neutral')}>{archetypeLabel(p.archetype)}</Badge>
      </div>
      <p className="mt-3 text-sm leading-relaxed text-ink">{p.backstory}</p>
      <p className="num mt-2 text-[11px] text-ink-faint">
        {p.model}
        {p.reasoning_effort ? ` · effort ${p.reasoning_effort}` : ''} · loss tolerance {pct(p.loss_tolerance_pct, 1)} ·
        patience {p.patience_days} d · leverage {num(p.leverage, 1)}×
      </p>

      <div className="mt-4">
        <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">reads</p>
        <div className="mt-2">
          <ReadingMap reads={p.reads} />
        </div>
        <p className="num mt-2 text-[11px] text-ink-faint">
          whale alert {p.sees_whale_alert ? 'yes' : 'no'} · retail chatter {p.sees_retail_chatter ? 'yes' : 'no'}
        </p>
      </div>

      <div className="mt-4">
        <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">
          wallet{hasDay ? ` · as of ${p.as_of}` : ''}
        </p>
        <div className="mt-1">
          <Row label="started with">
            {usd(p.initial_cash_usd)} · {pct(p.initial_btc_fraction * 100, 0)} in BTC
          </Row>
          {hasDay ? (
            <>
              <Row label="cash">{usd(p.cash_usd)}</Row>
              <Row label="btc">{btc(p.btc_units, 4)}</Row>
              <Row label="equity">{usd(p.equity_usd)}</Row>
              <Row label="P&L">
                {pctSigned(p.pnl_pct)} · realized {usdSigned(p.realized_pnl_usd)}
              </Row>
              <Row label="mood">{p.mood ?? 'n/a'}</Row>
            </>
          ) : (
            <p className="py-2 text-sm text-ink-dim">no stored day yet for this person</p>
          )}
        </div>
      </div>

      {hasDay && (
        <div className="mt-4 border-t border-line/60 pt-4">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="num mr-1 text-[10px] uppercase tracking-[0.18em] text-ink-faint">last actions</span>
            {p.last_actions.length === 0 ? (
              <span className="text-xs text-ink-dim">none</span>
            ) : (
              p.last_actions.map((act, i) => <ActionBadge key={`${act}-${i}`} action={act} />)
            )}
          </div>
          {p.last_journal && (
            <blockquote className="mt-3 border-l border-line pl-3 text-sm italic leading-relaxed text-ink">
              “{p.last_journal}”
            </blockquote>
          )}
        </div>
      )}
      <p className="mt-4 flex-1" />
      {a && <p className="border-t border-line/60 pt-3 text-xs leading-relaxed text-ink-faint">{a.rules}</p>}
    </article>
  )
}

function PeopleView({ data }: { data: PeopleOut }) {
  const [filter, setFilter] = useState<string>('all')
  const shown = useMemo(
    () => (filter === 'all' ? data.people : data.people.filter((p) => p.archetype === filter)),
    [data.people, filter],
  )
  const counts = useMemo(() => {
    const m = new Map<string, number>()
    for (const p of data.people) m.set(p.archetype, (m.get(p.archetype) ?? 0) + 1)
    return m
  }, [data.people])

  return (
    <div className="space-y-12">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setFilter('all')}
          aria-pressed={filter === 'all'}
          className={`num border px-3 py-1.5 text-[11px] uppercase tracking-wider transition-colors ${
            filter === 'all' ? 'border-ink bg-ink text-paper' : 'border-line text-ink-dim hover:border-ink hover:text-ink'
          }`}
        >
          all · {data.people.length}
        </button>
        {ARCHETYPES.map((a) => (
          <button
            key={a.id}
            type="button"
            onClick={() => setFilter(a.id)}
            aria-pressed={filter === a.id}
            className={`num border px-3 py-1.5 text-[11px] uppercase tracking-wider transition-colors ${
              filter === a.id ? 'border-ink bg-ink text-paper' : 'border-line text-ink-dim hover:border-ink hover:text-ink'
            }`}
          >
            {a.label} · {counts.get(a.id) ?? 0}
          </button>
        ))}
      </div>

      <Reveal>
        <Roster people={shown} />
        <Caption>
          {shown.length} of {data.people.length} people · population {data.population} · {data.symbol} · wallets as of{' '}
          {data.as_of ?? 'no stored day yet'}
        </Caption>
      </Reveal>

      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((p, i) => (
          <Reveal key={p.code} delay={Math.min(i, 8) * 0.04} className="h-full">
            <PersonCard p={p} />
          </Reveal>
        ))}
      </div>

      <p className="num text-xs uppercase tracking-wider text-warn/80">{SITE.disclaimer}</p>
    </div>
  )
}

export function People() {
  const people = useApi<PeopleOut>('/crowd/people')
  return (
    <>
      <PageHeader
        eyebrow="People"
        title="Thirty-six people, one market"
        lede="Every person was minted from one of six archetypes and then drawn their own wallet, loss tolerance, patience, leverage, backstory, reading map and model. What they hold today, and what they wrote in their journal, comes from the stored record."
      />
      <Section>
        <ApiBoundary state={people} what="the people" lines={8}>
          {(data) => <PeopleView data={data} />}
        </ApiBoundary>
      </Section>
    </>
  )
}
