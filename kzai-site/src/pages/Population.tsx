import { useMemo, useState } from 'react'
import { PersonLayers } from '../components/diagrams/SystemFigures'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { ApiBoundary, Caption } from '../components/ui/DataState'
import { PopulationBadge } from '../components/ui/PopulationBadge'
import { Reveal } from '../components/ui/Reveal'
import { Row } from '../components/ui/Stat'
import { ActionBadge } from '../components/ui/VerdictBadge'
import { ARCHETYPES, ARCHETYPE_BY_ID, archetypeHex, archetypeLabel } from '../data/personalities'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import { usePopulation } from '../hooks/usePopulation'
import type { People as PeopleOut, Person, ReflexSpec, ToolSpec } from '../lib/api'
import { NEWSPAPER_SECTIONS, SYMBOL } from '../lib/api'
import { coins, num, pct, pctSigned, titleCase, unitOf, usd, usdSigned } from '../lib/format'

function Th({ children, right = false }: { children: string; right?: boolean }) {
  return (
    <th className={`num px-3 py-3 text-[10px] font-medium uppercase tracking-wider ${right ? 'text-right' : ''}`}>
      {children}
    </th>
  )
}

/** Does this population carry the plan 019 keys at all? */
function hasPersonaKeys(people: Person[]): boolean {
  return people.some((p) => p.subtype || p.round || (p.follows && p.follows.length > 0) || (p.tools && Object.keys(p.tools).length > 0))
}

function Roster({ people, persona }: { people: Person[]; persona: boolean }) {
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[980px] text-left text-sm">
        <thead>
          <tr className="border-b border-line text-ink-faint">
            <Th>person</Th>
            <Th>archetype</Th>
            {persona && <Th>sub-type</Th>}
            {persona && <Th>round</Th>}
            <Th>model</Th>
            <Th right>loss tol.</Th>
            <Th right>patience</Th>
            <Th right>leverage</Th>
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
              {persona && <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.subtype ? titleCase(p.subtype) : 'n/a'}</td>}
              {persona && <td className="num px-3 py-2.5 text-xs text-ink-dim">{p.round ?? 'n/a'}</td>}
              <td className="num px-3 py-2.5 text-xs text-ink-dim">
                {p.model}
                {p.reasoning_effort ? ` · ${p.reasoning_effort}` : ''}
              </td>
              <td className="num px-3 py-2.5 text-right text-ink-dim">{pct(p.loss_tolerance_pct, 1)}</td>
              <td className="num px-3 py-2.5 text-right text-ink-dim">{p.patience_days} d</td>
              <td className="num px-3 py-2.5 text-right text-ink-dim">{num(p.leverage, 1)}×</td>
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

// Python's weekday(): Monday is 0.
const WEEKDAYS = ['Mondays', 'Tuesdays', 'Wednesdays', 'Thursdays', 'Fridays', 'Saturdays', 'Sundays']

const asNum = (v: unknown): number | null => (typeof v === 'number' && !Number.isNaN(v) ? v : null)

/**
 * The person's reflexes as plain lines. Stops and targets pair with the
 * share they sell; DCA and rebalancing are small objects. Anything the site
 * does not know yet is printed as key = value rather than dropped.
 */
function reflexLines(reflexes: Record<string, ReflexSpec>): string[] {
  const r = { ...reflexes }
  const lines: string[] = []
  const take = (k: string) => {
    const v = r[k]
    delete r[k]
    return v
  }
  const stop = asNum(take('stop_loss_pct'))
  const stopSell = asNum(take('stop_sell_pct'))
  if (stop !== null) lines.push(`stop at −${num(Math.abs(stop), 1)}%${stopSell !== null ? ` · sells ${num(stopSell, 0)}%` : ''}`)
  else if (stopSell !== null) lines.push(`stop sells ${num(stopSell, 0)}%`)
  const target = asNum(take('take_profit_pct'))
  const targetSell = asNum(take('take_profit_sell_pct'))
  if (target !== null) lines.push(`target at +${num(target, 1)}%${targetSell !== null ? ` · sells ${num(targetSell, 0)}%` : ''}`)
  else if (targetSell !== null) lines.push(`target sells ${num(targetSell, 0)}%`)
  const dca = take('dca')
  if (dca && typeof dca === 'object') {
    const pctCash = asNum(dca.pct_cash)
    const day = asNum(dca.weekday)
    lines.push(`DCA ${pctCash !== null ? `${num(pctCash, 1)}% of cash` : 'n/a'}${day !== null && WEEKDAYS[day] ? ` on ${WEEKDAYS[day]}` : ''}`)
  }
  const reb = take('rebalance')
  if (reb && typeof reb === 'object') {
    const w = asNum(reb.target_asset_weight)
    const band = asNum(reb.band)
    lines.push(`rebalance to ${w !== null ? `${num(w * 100, 0)}% in coins` : 'n/a'}${band !== null ? ` ± ${num(band * 100, 0)}%` : ''}`)
  }
  for (const [k, v] of Object.entries(r)) {
    const label = k.replace(/_/g, ' ')
    if (v === null || v === undefined) lines.push(`${label} n/a`)
    else if (typeof v === 'number') lines.push(`${label} ${num(v, 1)}`)
    else lines.push(`${label} ${Object.entries(v).map(([a, b]) => `${a.replace(/_/g, ' ')} ${b ?? 'n/a'}`).join(', ')}`)
  }
  return lines
}

/** A tool and its daily budget; null when the person may not use it (budget 0 or false). */
function toolLine(name: string, spec: ToolSpec): string | null {
  const label = name.replace(/_/g, ' ')
  if (spec === null || spec === false || spec === 0) return null
  if (typeof spec === 'number') return `${label} · ${spec}/day`
  if (typeof spec === 'object') {
    if (spec.per_day === 0) return null
    const parts: string[] = []
    if (typeof spec.per_day === 'number') parts.push(`${spec.per_day}/day`)
    if (typeof spec.topic === 'string') parts.push(spec.topic)
    return parts.length ? `${label} · ${parts.join(' · ')}` : label
  }
  return label
}

function CodeLinks({ codes }: { codes: string[] }) {
  return (
    <span className="num">
      {codes.map((c, i) => (
        <span key={c}>
          {i > 0 ? ', ' : ''}
          <a href={`#${c}`} className="text-ink underline decoration-line underline-offset-4 hover:decoration-ink">
            {c}
          </a>
        </span>
      ))}
    </span>
  )
}

function PersonCard({ p, persona, symbol }: { p: Person; persona: boolean; symbol: string }) {
  const a = ARCHETYPE_BY_ID[p.archetype]
  const color = archetypeHex(p.archetype)
  const hasDay = p.as_of !== null && p.equity_usd !== null
  const follows = p.follows ?? []
  const friends = Object.entries(p.friends ?? {})
  const groups = p.groups ?? []
  const tools = Object.entries(p.tools ?? {})
    .map(([k, v]) => toolLine(k, v))
    .filter((x): x is string => x !== null)
  const reflexes = reflexLines(p.reflexes ?? {})
  const beliefs = p.beliefs ?? []
  const words = p.recent_messages ?? []
  return (
    <article id={p.code} className="panel flex h-full scroll-mt-24 flex-col border-l-2 p-6" style={{ borderLeftColor: color }}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="num text-base font-bold text-ink">{p.code}</h3>
        <div className="flex flex-wrap items-center gap-1.5">
          {p.round && <Badge tone={p.round === 'A' ? 'signature' : 'neutral'}>round {p.round}</Badge>}
          <Badge tone={a?.tone === 'signature' ? 'signature' : (a?.tone ?? 'neutral')}>{archetypeLabel(p.archetype)}</Badge>
        </div>
      </div>
      {p.subtype && <p className="num mt-1 text-[11px] uppercase tracking-[0.16em] text-ink-faint">{titleCase(p.subtype)}</p>}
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

      {persona && (
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">reflexes · run in code</p>
            {reflexes.length === 0 ? (
              <p className="mt-1 text-xs text-ink-dim">none set</p>
            ) : (
              <ul className="num mt-1 space-y-0.5 text-[11px] text-ink-dim">
                {reflexes.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            )}
          </div>
          <div>
            <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">tools · read-only</p>
            {tools.length === 0 ? (
              <p className="mt-1 text-xs text-ink-dim">none</p>
            ) : (
              <ul className="num mt-1 space-y-0.5 text-[11px] text-ink-dim">
                {tools.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {persona && (follows.length > 0 || friends.length > 0 || groups.length > 0) && (
        <div className="mt-4">
          <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">who they listen to</p>
          <dl className="mt-1 space-y-1 text-[11px] text-ink-dim">
            {follows.length > 0 && (
              <div className="flex gap-2">
                <dt className="num shrink-0 text-ink-faint">follows</dt>
                <dd>
                  <CodeLinks codes={follows} />
                </dd>
              </div>
            )}
            {friends.length > 0 && (
              <div className="flex gap-2">
                <dt className="num shrink-0 text-ink-faint">friends</dt>
                <dd>
                  {friends.map(([c, note], i) => (
                    <span key={c}>
                      {i > 0 ? '; ' : ''}
                      <a href={`#${c}`} className="num text-ink underline decoration-line underline-offset-4 hover:decoration-ink">
                        {c}
                      </a>
                      {note ? ` — ${note}` : ''}
                    </span>
                  ))}
                </dd>
              </div>
            )}
            {groups.length > 0 && (
              <div className="flex gap-2">
                <dt className="num shrink-0 text-ink-faint">groups</dt>
                <dd className="num">{groups.join(', ')}</dd>
              </div>
            )}
          </dl>
        </div>
      )}

      <div className="mt-4">
        <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">
          wallet{hasDay ? ` · as of ${p.as_of}` : ''}
        </p>
        <div className="mt-1">
          <Row label="started with">
            {usd(p.initial_cash_usd)} · {pct(p.initial_asset_fraction * 100, 0)} in {unitOf(symbol)}
          </Row>
          {hasDay ? (
            <>
              <Row label="cash">{usd(p.cash_usd)}</Row>
              <Row label={unitOf(symbol).toLowerCase()}>{coins(p.units, symbol, 4)}</Row>
              <Row label="equity">{usd(p.equity_usd)}</Row>
              <Row label="P&L">
                {pctSigned(p.pnl_pct)} · realized {usdSigned(p.realized_pnl_usd)}
              </Row>
              {p.deposits_total_usd !== null && p.deposits_total_usd > 0 && (
                <Row label="deposited · not a gain">{usd(p.deposits_total_usd)}</Row>
              )}
              <Row label="mood">{p.mood ?? 'n/a'}</Row>
            </>
          ) : (
            <p className="py-2 text-sm text-ink-dim">no stored day yet for this person</p>
          )}
        </div>
      </div>

      {persona && (
        <div className="mt-4 border-t border-line/60 pt-4">
          <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">
            beliefs{p.beliefs_as_of ? ` · as of ${p.beliefs_as_of}` : ''}
          </p>
          {beliefs.length === 0 ? (
            <p className="mt-1 text-xs text-ink-dim">no beliefs yet — the first reflection is written on a Sunday</p>
          ) : (
            <ul className="mt-2 space-y-2">
              {beliefs.map((b, i) => (
                <li key={i} className="text-sm leading-relaxed text-ink">
                  {b.text}
                  {b.from_fact && <span className="num block text-[10px] text-ink-faint">from · {b.from_fact}</span>}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {persona && words.length > 0 && (
        <div className="mt-4 border-t border-line/60 pt-4">
          <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">recent words · last 7 days</p>
          <ul className="mt-2 space-y-2">
            {words.map((m, i) => (
              <li key={i} className="text-sm leading-relaxed text-ink">
                “{m.text}”
                <span className="num block text-[10px] uppercase tracking-wider text-ink-faint">
                  {m.date} · round {m.round} · {m.kind}
                  {m.to && m.kind !== 'post' ? ` → ${m.to}` : ''}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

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

/** Cards grouped archetype → sub-type, with the sub-type heading only where the population has them. */
function Groups({ people, persona, symbol }: { people: Person[]; persona: boolean; symbol: string }) {
  const order: string[] = ARCHETYPES.map((a) => a.id)
  for (const p of people) if (!order.includes(p.archetype)) order.push(p.archetype)
  let i = 0
  return (
    <div className="space-y-14">
      {order.map((arch) => {
        const rows = people.filter((p) => p.archetype === arch)
        if (rows.length === 0) return null
        const subtypes = Array.from(new Set(rows.map((p) => p.subtype ?? '')))
        const equity = rows.reduce((s, p) => s + (p.equity_usd ?? 0), 0)
        return (
          <section key={arch} aria-labelledby={`grp-${arch}`}>
            <div className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line pb-3">
              <h2 id={`grp-${arch}`} className="text-2xl text-ink">
                {archetypeLabel(arch)}
              </h2>
              <p className="num text-[11px] text-ink-faint">
                {rows.length} {rows.length === 1 ? 'person' : 'people'} · {rows.some((p) => p.equity_usd !== null) ? usd(equity) : 'n/a'} today
                {persona && subtypes.filter(Boolean).length > 0 ? ` · ${subtypes.filter(Boolean).length} sub-types` : ''}
              </p>
            </div>
            <div className="mt-6 space-y-8">
              {subtypes.map((st) => {
                const members = rows.filter((p) => (p.subtype ?? '') === st)
                return (
                  <div key={st || 'none'}>
                    {st && (
                      <p className="num mb-4 text-[11px] uppercase tracking-[0.18em] text-signature">
                        {titleCase(st)} · {members.length}
                      </p>
                    )}
                    <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                      {members.map((p) => {
                        const delay = Math.min(i, 8) * 0.04
                        i += 1
                        return (
                          <Reveal key={p.code} delay={delay} className="h-full">
                            <PersonCard p={p} persona={persona} symbol={symbol} />
                          </Reveal>
                        )
                      })}
                    </div>
                  </div>
                )
              })}
            </div>
          </section>
        )
      })}
    </div>
  )
}

function PeopleView({ data }: { data: PeopleOut }) {
  const { requested } = usePopulation()
  const [filter, setFilter] = useState<string>('all')
  const persona = useMemo(() => hasPersonaKeys(data.people), [data.people])
  const shown = useMemo(
    () => (filter === 'all' ? data.people : data.people.filter((p) => p.archetype === filter)),
    [data.people, filter],
  )
  const counts = useMemo(() => {
    const m = new Map<string, number>()
    for (const p of data.people) m.set(p.archetype, (m.get(p.archetype) ?? 0) + 1)
    return m
  }, [data.people])
  const nSubtypes = new Set(data.people.map((p) => p.subtype).filter(Boolean)).size

  return (
    <div className="space-y-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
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
        <PopulationBadge nPeople={data.people.length} requested={requested} resetTo="/people" />
      </div>

      <Reveal>
        <Roster people={shown} persona={persona} />
        <Caption>
          {shown.length} of {data.people.length} people
          {persona ? ` · ${nSubtypes} sub-types` : ' · a checklist population: no sub-types, rounds, tools or talk'} · {data.symbol} ·
          wallets as of {data.as_of ?? 'no stored day yet'}
        </Caption>
      </Reveal>

      <Groups people={shown} persona={persona} symbol={data.symbol} />

    </div>
  )
}

export function Population() {
  usePageMeta('Population', 'Every person in the KZAI population: temperament, wallet, reflexes, reading map, friends and the words they left this week.')
  const { requested, withPop } = usePopulation()
  const people = useApi<PeopleOut>(withPop(`/crowd/people/${SYMBOL}`))
  return (
    <>
      <PageHeader
        eyebrow="The population"
        title={people.status === 'ok' ? `${people.data.people.length} people this voyage.` : 'The people this voyage.'}
        lede="Each one keeps a diary. Every person belongs to a temperament and a sub-type within it, with a wallet, reflexes they set for themselves, a reading map, people they follow, groups they sit in and a voice of their own. What they hold today and what they said this week comes from the stored record."
      />
      {!requested && (
        <Section eyebrow="One person" title="Six layers and a wallet.">
          <Reveal>
            <div className="panel p-5 sm:p-9">
              <PersonLayers people={people.status === 'ok' ? people.data.people : undefined} />
            </div>
          </Reveal>
        </Section>
      )}
      <Section>
        <ApiBoundary state={people} what="the people" lines={8}>
          {(data) => <PeopleView data={data} />}
        </ApiBoundary>
      </Section>
    </>
  )
}
