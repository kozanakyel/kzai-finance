import { useMemo, type ReactNode } from 'react'
import { useCoin } from '../hooks/useCoin'
import { Link } from 'react-router-dom'
import { PopulationDial } from '../components/diagrams/PopulationDial'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { ApiBoundary } from '../components/ui/DataState'
import { PopulationBadge } from '../components/ui/PopulationBadge'
import { Reveal } from '../components/ui/Reveal'
import { StudyLink } from '../components/ui/StudyLink'
import { archetypeHex, archetypeInk, archetypeLabel } from '../data/personalities'
import { useApi } from '../hooks/useApi'
import { usePageMeta } from '../hooks/usePageMeta'
import { usePopulation } from '../hooks/usePopulation'
import type { CrowdDay, CrowdLatest, CrowdRecord, People as PeopleOut, Person } from '../lib/api'

import { titleCase, usd } from '../lib/format'

/**
 * The population as a crowd: how it is made up, how much risk each kind
 * carries, who listens to whom and how it stands today. Nothing about any
 * one person's life, rules or words is shown here; each day's messages and
 * orders are on /today.
 */

/** Temperaments from the biggest wallets to the most skittish, so colours read in a steady order. */
const ORDER = ['whale_accumulator', 'methodical_investor', 'cautious_investor', 'fomo_trader', 'speculator', 'panic_seller']

const PLURAL: Record<string, [string, string]> = {
  whale_accumulator: ['whale', 'whales'],
  methodical_investor: ['methodical investor', 'methodical investors'],
  cautious_investor: ['cautious investor', 'cautious investors'],
  fomo_trader: ['FOMO trader', 'FOMO traders'],
  speculator: ['speculator', 'speculators'],
  panic_seller: ['panic seller', 'panic sellers'],
}

const ONES = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen']
const TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']

function words(n: number): string {
  if (n < 20) return ONES[n]
  if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? `-${ONES[n % 10]}` : '')
  return String(n)
}

function cap(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1)
}

function plural(id: string, n: number): string {
  const p = PLURAL[id] ?? [archetypeLabel(id).toLowerCase(), `${archetypeLabel(id).toLowerCase()}s`]
  return n === 1 ? p[0] : p[1]
}

function listJoin(xs: string[]): string {
  if (xs.length <= 1) return xs.join('')
  return `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`
}

function median(xs: number[]): number {
  const s = [...xs].sort((a, b) => a - b)
  const m = Math.floor(s.length / 2)
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
}

function days(n: number): string {
  return n === 1 ? 'a day' : `${n} days`
}

function niceMax(v: number, step: number): number {
  return Math.max(step, Math.ceil(v / step) * step)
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

function Panel({ title, children, className = '' }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <div className={`flex min-w-0 flex-col gap-3 rounded-none border border-hair px-5 py-5 sm:px-6 ${className}`}>
      {title && <p className="num text-[11.5px] uppercase tracking-[0.08em] text-sea">{title}</p>}
      {children}
    </div>
  )
}

function Dot({ id, size = 12 }: { id: string; size?: number }) {
  return <span className="inline-block shrink-0 rounded-full" style={{ width: size, height: size, backgroundColor: archetypeHex(id) }} aria-hidden />
}

function Stack({ label, values, total }: { label: string; values: [string, number][]; total: number }) {
  return (
    <div className="flex flex-col gap-2">
      <span className="text-[13px] text-ink-soft">{label}</span>
      <span className="flex h-10 overflow-hidden rounded-none">
        {values.map(([id, v]) => {
          const w = total > 0 ? (v / total) * 100 : 0
          return (
            <span
              key={id}
              title={`${archetypeLabel(id)} · ${w.toFixed(1)}%`}
              className="num flex items-center justify-center overflow-hidden whitespace-nowrap border-r-2 border-panel text-xs font-semibold last:border-r-0"
              style={{ width: `${w}%`, backgroundColor: archetypeHex(id), color: archetypeInk(id) }}
            >
              {w >= 6 ? `${w.toFixed(0)}%` : ''}
            </span>
          )
        })}
      </span>
    </div>
  )
}

/** One unlabelled dot per person on a scale, one row per temperament. */
function DotStrip({ title, note, people, value, max, ticks, fmt, kinds }: {
  title: string
  note: string
  people: Person[]
  value: (p: Person) => number
  max: number
  ticks: number[]
  fmt: (t: number) => string
  kinds: string[]
}) {
  const min = ticks[0]
  const x = (v: number) => ((v - min) / (max - min || 1)) * 100
  return (
    <Panel>
      <div className="flex flex-wrap justify-between gap-1.5">
        <p className="num text-[11.5px] uppercase tracking-[0.08em] text-sea">{title}</p>
        <span className="text-[13px] text-ink-faint">{note}</span>
      </div>
      <div className="relative mx-2 mb-7 mt-1" style={{ height: 16 + kinds.length * 14 }} role="img" aria-label={`${title}: ${note}`}>
        {ticks.map((t) => (
          <span key={t} className="absolute inset-y-0 border-l border-hair" style={{ left: `${x(t)}%` }}>
            <span className="num absolute -bottom-6 -translate-x-1/2 whitespace-nowrap text-[11px] text-ink-faint">{fmt(t)}</span>
          </span>
        ))}
        {people.map((p) => (
          <span
            key={p.code}
            className="absolute size-3.5 rounded-full border-[1.5px] border-panel"
            style={{ left: `calc(${x(Math.min(value(p), max))}% - 7px)`, top: 8 + kinds.indexOf(p.archetype) * 14, backgroundColor: archetypeHex(p.archetype) }}
            aria-hidden
          />
        ))}
      </div>
    </Panel>
  )
}

function Bar({ title, parts, total, sub }: { title: string; parts: { label: string; n: number; bg: string; fg: string }[]; total: number; sub?: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-sm font-semibold text-ink">{title}</span>
      <span className="flex h-[30px] overflow-hidden rounded-lg">
        {parts
          .filter((p) => p.n > 0)
          .map((p) => (
            <span
              key={p.label}
              className="num @container flex items-center overflow-hidden whitespace-nowrap pl-2.5 text-xs font-semibold"
              style={{ width: `${(p.n / total) * 100}%`, backgroundColor: p.bg, color: p.fg }}
            >
              {/* the label shows only where the whole of it fits; the line below always has it */}
              {p.n / total >= 0.25 && (
                <>
                  <span className={`hidden ${`${p.label} ${p.n}`.length > 10 ? '@min-[92px]:inline' : '@min-[74px]:inline'}`}>{p.label}&nbsp;</span>
                  {p.n}
                </>
              )}
            </span>
          ))}
      </span>
      <span className="num text-xs text-ink-soft">{parts.filter((p) => p.n > 0).map((p) => `${p.label} ${p.n}`).join(' · ')}</span>
      {sub && <span className="text-[12.5px] text-ink-faint">{sub}</span>}
    </div>
  )
}

function CrowdView({ data, coinPct }: { data: PeopleOut; coinPct: number | null }) {
  const { requested, href } = usePopulation()
  const people = data.people
  const n = people.length
  // The studies linked below measured this population, not the archived ones.
  const studied = data.population === 'crowd-v3'
  const kinds = useMemo(() => {
    const present = new Set(people.map((p) => p.archetype))
    return [...ORDER.filter((id) => present.has(id)), ...[...present].filter((id) => !ORDER.includes(id))]
  }, [people])
  const of = (id: string) => people.filter((p) => p.archetype === id)
  const eq = (p: Person) => p.equity_usd ?? 0
  const total = people.reduce((s, p) => s + eq(p), 0)
  const heads = kinds.map((id) => [id, of(id).length] as [string, number])
  const money = kinds.map((id) => [id, of(id).reduce((s, p) => s + eq(p), 0)] as [string, number])
  const nSub = new Set(people.map((p) => p.subtype).filter(Boolean)).size

  // the temperament whose money share most outweighs its head share
  const lead = kinds
    .map((id) => ({ id, h: of(id).length / n, m: total > 0 ? money.find((x) => x[0] === id)![1] / total : 0 }))
    .sort((a, b) => b.m - b.h - (a.m - a.h))[0]
  const leadN = of(lead.id).length

  const persona = people.some((p) => p.subtype)
  const hasRound = people.some((p) => p.round)
  const follows = people.flatMap((p) => (p.follows ?? []).map((f) => [p, people.find((q) => q.code === f)] as const)).filter((x): x is readonly [Person, Person] => !!x[1])
  const inside = follows.filter(([a, b]) => a.archetype === b.archetype).length
  const received = new Map<string, number>()
  for (const [, b] of follows) received.set(b.code, (received.get(b.code) ?? 0) + 1)
  const top = [...received.entries()].sort((a, b) => b[1] - a[1]).slice(0, 2)
  const topN = top.reduce((s, [, v]) => s + v, 0)
  const topKinds = top.map(([code]) => titleCase(people.find((p) => p.code === code)?.subtype ?? '').toLowerCase()).filter(Boolean)
  const nobody = people.filter((p) => !received.has(p.code)).length
  const groups = new Map<string, Person[]>()
  for (const p of people) for (const g of p.groups ?? []) groups.set(g, [...(groups.get(g) ?? []), p])
  const inGroups = people.filter((p) => (p.groups ?? []).length > 0).length
  const matrix = (a: string, b: string) => follows.filter(([x, y]) => x.archetype === a && y.archetype === b).length
  const mMax = Math.max(1, ...kinds.flatMap((a) => kinds.map((b) => matrix(a, b))))

  const longest = [...kinds].sort((a, b) => median(of(b).map((p) => p.patience_days)) - median(of(a).map((p) => p.patience_days)))
  const borrowers = kinds.filter((id) => of(id).some((p) => p.leverage > 1))
  const maxLt = niceMax(Math.max(...people.map((p) => p.loss_tolerance_pct)), 10)
  const maxPat = niceMax(Math.max(...people.map((p) => p.patience_days)), 20)
  const maxLev = niceMax(Math.max(...people.map((p) => p.leverage)), 1)
  const range = (xs: number[], f: (v: number) => string) => `${f(Math.min(...xs))} to ${f(Math.max(...xs))}`

  const moods = new Map<string, number>()
  for (const p of people) if (p.mood) moods.set(p.mood, (moods.get(p.mood) ?? 0) + 1)
  const moodList = [...moods.entries()].sort((a, b) => b[1] - a[1])
  const holding = people.filter((p) => (p.units ?? 0) > 0)
  const cashOnly = people.filter((p) => p.units !== null && (p.units ?? 0) <= 0)
  const calm = people.filter((p) => p.mood && p.mood !== moodList[0]?.[0])
  const calmAreCash = calm.length > 0 && calm.length === cashOnly.length && calm.every((p) => cashOnly.includes(p))
  const withPnl = people.filter((p): p is Person & { pnl_pct: number } => p.pnl_pct !== null)
  const matchCoin = coinPct === null ? 0 : withPnl.filter((p) => Math.abs(p.pnl_pct - coinPct) < 0.005).length
  const pnlLo = Math.floor(Math.min(...withPnl.map((p) => p.pnl_pct), coinPct ?? 0, 0) / 2) * 2
  const pnlHi = Math.ceil(Math.max(...withPnl.map((p) => p.pnl_pct), 0) / 2) * 2
  const px = (v: number) => ((v - pnlLo) / (pnlHi - pnlLo || 1)) * 100
  const stacks = new Map<number, number>()
  const pnlDots = [...withPnl].sort((a, b) => a.pnl_pct - b.pnl_pct).map((p) => {
    const bin = Math.round(p.pnl_pct)
    const k = stacks.get(bin) ?? 0
    stacks.set(bin, k + 1)
    return { p, k }
  })
  const stackH = Math.max(1, ...stacks.values()) * 15 + 10
  // at most about eight labels, so they never run into each other on a narrow panel
  const pnlStep = [2, 5, 10, 20, 25, 50, 100].find((st) => (pnlHi - pnlLo) / st <= 7) ?? 200
  const pnlFirst = Math.ceil(pnlLo / pnlStep) * pnlStep
  const pnlTicks = Array.from({ length: Math.floor((pnlHi - pnlFirst) / pnlStep) + 1 }, (_, i) => pnlFirst + i * pnlStep)
  const asOf = data.as_of ? new Date(`${data.as_of}T00:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' }) : null

  return (
    <div className="space-y-16 sm:space-y-20">
      {requested && <PopulationBadge nPeople={n} requested={requested} resetTo="/population" />}

      {/* heads against money */}
      <Reveal>
        <section aria-label="The crowd in one line" className="flex flex-col gap-5 bg-black p-5 text-paper sm:p-8">
          <div className="flex flex-col gap-2.5">
            <p className="num text-[11.5px] uppercase leading-relaxed tracking-[0.08em] text-sea-light">
              {n} people · {usd(total)} between them · {kinds.length} temperaments{persona ? ` · ${nSub} sub-types` : ''}
            </p>
            <p className="max-w-4xl font-display text-[26px] font-light leading-[1.12] sm:text-[40px]">
              {cap(words(leadN))} {plural(lead.id, leadN)} {leadN === 1 ? 'is' : 'are'} {(lead.h * 100).toFixed(0)}% of the people and {(lead.m * 100).toFixed(0)}% of the money.
            </p>
          </div>
          <div className="flex flex-col gap-3.5 rounded-none bg-panel p-4 text-ink sm:p-5">
            <Stack label={`By head · ${n} people`} values={heads} total={n} />
            <Stack label={`By money · ${usd(total)}`} values={money} total={total} />
            <div className="flex flex-wrap gap-x-4 gap-y-2">
              {kinds.map((id) => (
                <span key={id} className="inline-flex items-center gap-1.5 text-[13px]">
                  <span className="size-3 rounded-[3px]" style={{ backgroundColor: archetypeHex(id) }} aria-hidden />
                  {archetypeLabel(id)}
                </span>
              ))}
            </div>
          </div>
          <p className="text-[13px] leading-relaxed text-paper-dim">
            This is why the day page counts herding twice, by heads and by capital: a few large wallets can move the flow while most people sit still.
          </p>
          {studied && <StudyLink id="v4" at="#implemented-quantities" dark>How heads and dollars are counted separately</StudyLink>}
        </section>
      </Reveal>

      {/* temperaments */}
      <Reveal>
        <Head eyebrow={`${cap(words(kinds.length))} temperaments`} title={persona ? `${cap(words(kinds.length))} kinds of people, ${words(nSub)} ways of being them.` : `${cap(words(kinds.length))} kinds of people.`}>
          {persona
            ? `Each temperament splits into sub-types.${hasRound ? ` ${cap(words(people.filter((p) => p.round === 'A').length))} people post first each day; everyone else reads them and answers the same day.` : ''}`
            : 'A checklist population: no sub-types, rounds or talk.'}
        </Head>
        {studied && (
          <div className="mt-4">
            <StudyLink id="v41" at="#separating-people-from-roles">Do two people of the same kind still choose differently?</StudyLink>
          </div>
        )}
        <div className="mt-6 grid gap-3.5 md:grid-cols-2 lg:grid-cols-3">
          {kinds.map((id) => {
            const ps = of(id)
            const subs = new Map<string, number>()
            for (const p of ps) if (p.subtype) subs.set(p.subtype, (subs.get(p.subtype) ?? 0) + 1)
            const ra = ps.filter((p) => p.round === 'A').length
            const share = total > 0 ? (money.find((x) => x[0] === id)![1] / total) * 100 : 0
            return (
              <article key={id} className="flex min-w-0 flex-col gap-2.5 rounded-none border border-hair px-5 py-4">
                <div className="flex flex-wrap items-center gap-2.5">
                  <Dot id={id} size={16} />
                  <span className="text-base font-semibold text-ink">{archetypeLabel(id)}</span>
                </div>
                <span className="num text-[12.5px] text-ink">
                  {ps.length} {ps.length === 1 ? 'person' : 'people'} · {share.toFixed(0)}% of the money
                </span>
                {subs.size > 0 && (
                  <span className="num text-xs leading-relaxed text-ink-faint">
                    {[...subs.entries()].map(([k, v]) => `${titleCase(k).toLowerCase()} ${v}`).join(' · ')}
                  </span>
                )}
                {hasRound && <span className="text-[13.5px] text-ink-soft">{ra ? `${ra} of them post first, in round A` : 'all post in round B'}</span>}
              </article>
            )
          })}
        </div>
      </Reveal>

      {/* risk */}
      <Reveal>
        <Head
          eyebrow="How much risk each kind carries"
          title={`${cap(plural(longest[0], 2))} wait about ${days(median(of(longest[0]).map((p) => p.patience_days)))} before acting; ${plural(longest[longest.length - 1], 2)}, about ${days(median(of(longest[longest.length - 1]).map((p) => p.patience_days)))}.`}
        >
          Every person sets their own limits once, at the start, and keeps them. Each row of dots is one temperament, in the same colours as above.
          {borrowers.length > 0 ? ` ${cap(listJoin(borrowers.map((id) => plural(id, 2))))} borrow; nobody else does.` : ' Nobody borrows.'}
        </Head>
        {studied && (
          <div className="mt-4">
            <StudyLink id="v4" at="#stops-explain-the-sign-of-all-five-sales">Stop-losses explain all five sell verdicts on Bitcoin</StudyLink>
          </div>
        )}
        <div className="mt-6 flex flex-col gap-3.5">
          <DotStrip
            title="How far a loss may run before they cut"
            note={`loss tolerance · ${range(people.map((p) => p.loss_tolerance_pct), (v) => `${v}%`)}`}
            people={people}
            value={(p) => p.loss_tolerance_pct}
            max={maxLt}
            ticks={Array.from({ length: maxLt / 10 + 1 }, (_, i) => i * 10)}
            fmt={(t) => `${t}%`}
            kinds={kinds}
          />
          <DotStrip
            title="How long they wait before acting"
            note={`patience · ${range(people.map((p) => p.patience_days), (v) => `${v} ${v === 1 ? 'day' : 'days'}`)}`}
            people={people}
            value={(p) => p.patience_days}
            max={maxPat}
            ticks={Array.from({ length: maxPat / 20 + 1 }, (_, i) => i * 20)}
            fmt={(t) => `${t} d`}
            kinds={kinds}
          />
          {borrowers.length > 0 && (
            <DotStrip
              title="How much they borrow"
              note={`leverage · ${range(people.map((p) => p.leverage), (v) => `${v}×`)}`}
              people={people}
              value={(p) => p.leverage}
              max={maxLev}
              ticks={Array.from({ length: maxLev }, (_, i) => i + 1)}
              fmt={(t) => `${t}×`}
              kinds={kinds}
            />
          )}
        </div>
      </Reveal>

      {/* who listens to whom */}
      {follows.length > 0 && (
        <Reveal>
          <Head eyebrow="Who listens to whom" title={inside * 2 > follows.length ? 'Most people listen to their own kind.' : 'People listen across temperaments.'}>
            Each person follows a few others and reads their posts before deciding.
            {top.length === 2 && ` Attention is concentrated: two people collect ${((topN / follows.length) * 100).toFixed(0)}% of all follows`}
            {top.length === 2 && nobody * 2 > n ? ', and more than half the crowd is followed by no one.' : top.length === 2 ? '.' : ''}
          </Head>
          {studied && (
            <div className="mt-4 flex flex-col items-start gap-1.5">
              <StudyLink id="v41" at="#finding">What changed for readers when one trader’s posts were hidden</StudyLink>
              <StudyLink id="v3" at="#sec-follows">How people came to follow each other</StudyLink>
            </div>
          )}
          <div className="mt-6 flex flex-wrap gap-3.5">
            <Panel title="Follows · row follows column" className="flex-[3_1_520px]">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[560px] table-fixed border-collapse">
                  <colgroup>
                    <col className="w-[170px]" />
                    {kinds.map((b) => (
                      <col key={b} />
                    ))}
                  </colgroup>
                  <thead>
                    <tr>
                      <th />
                      {kinds.map((b) => (
                        <th key={b} scope="col" className="num p-1.5 text-center text-[10.5px] font-medium text-ink-faint">
                          <Dot id={b} />
                          <br />
                          {archetypeLabel(b).split(' ')[0]}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {kinds.map((a) => (
                      <tr key={a}>
                        <th scope="row" className="whitespace-nowrap py-1.5 pr-2.5 text-left text-[13px] font-medium text-ink">
                          <span className="inline-flex items-center gap-1.5">
                            <Dot id={a} size={10} />
                            {archetypeLabel(a)}
                          </span>
                        </th>
                        {kinds.map((b) => {
                          const v = matrix(a, b)
                          const op = v === 0 ? 0 : 0.18 + (0.82 * v) / mMax
                          return (
                            <td key={b} className="p-[3px]">
                              <span
                                className="num flex h-10 items-center justify-center rounded-lg text-[13px] font-semibold"
                                style={{ backgroundColor: `rgba(35,70,90,${op.toFixed(2)})`, color: op > 0.55 ? '#f2e9d8' : '#111111' }}
                              >
                                {v || ''}
                              </span>
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
            <Panel title="The numbers" className="flex-[2_1_300px]">
              {[
                [String(follows.length), 'follows in all'],
                [`${inside} of ${follows.length}`, 'stay inside their own temperament'],
                ...(top.length === 2 ? [[`${topN} of ${follows.length}`, `go to just two people${topKinds.length === 2 ? `, a ${topKinds[0]} and a ${topKinds[1]}` : ''}`]] : []),
                [`${nobody} of ${n}`, 'are followed by nobody'],
                ...(groups.size > 0 ? [[`${inGroups} of ${n}`, `sit in one of ${words(groups.size)} evening groups`]] : []),
              ].map(([k, v]) => (
                <div key={v} className="flex items-baseline gap-3 py-1">
                  <span className="w-24 shrink-0 font-display text-[22px] font-light text-ink">{k}</span>
                  <span className="text-sm text-ink-soft">{v}</span>
                </div>
              ))}
            </Panel>
          </div>
          {groups.size > 0 && (
            <Panel title="Evening groups · one dot per member" className="mt-3.5">
              <div className="grid gap-x-7 sm:grid-cols-2">
                {[...groups.entries()]
                  .sort((a, b) => b[1].length - a[1].length)
                  .map(([g, ms]) => (
                    <div key={g} className="flex flex-col gap-1.5 border-b border-hair py-2.5">
                      <div className="flex justify-between gap-3">
                        <span className="num text-[13.5px] font-semibold text-ink"># {g}</span>
                        <span className="num text-xs text-ink-faint">{ms.length} members</span>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {[...ms]
                          .sort((a, b) => kinds.indexOf(a.archetype) - kinds.indexOf(b.archetype))
                          .map((p) => (
                            <Dot key={p.code} id={p.archetype} size={18} />
                          ))}
                      </div>
                    </div>
                  ))}
              </div>
            </Panel>
          )}
        </Reveal>
      )}

      {/* today */}
      <Reveal>
        <Head
          eyebrow={`Where they stand${asOf ? ` · ${asOf}` : ''}`}
          title={`${cap(words(moodList[0]?.[1] ?? 0))} ${moodList[0]?.[0] ?? 'n/a'}, ${words(cashOnly.length)} in cash.`}
        >
          {matchCoin > 0 && coinPct !== null
            ? `${cap(words(matchCoin))} ${matchCoin === 1 ? 'person is' : 'people are'} down exactly what the coin moved, ${coinPct < 0 ? '−' : '+'}${Math.abs(coinPct).toFixed(2)}%: every coin they hold was bought on day one. `
            : ''}
          What each person did today, and why, is on the day page.
        </Head>
        <div className="mt-6 flex flex-wrap gap-3.5">
          <Panel className="flex-[2_1_320px]">
            <Bar
              title="Mood"
              total={n}
              parts={moodList.map(([m, v], i) => ({ label: m, n: v, bg: i === 0 ? '#a8441f' : '#ebe7de', fg: i === 0 ? '#f2e9d8' : '#111111' }))}
              sub={calmAreCash ? `the ${words(calm.length)} who are not ${moodList[0][0]} are the ${words(cashOnly.length)} with no coins` : undefined}
            />
            <Bar
              title="Holding coins"
              total={n}
              parts={[
                { label: 'in coins', n: holding.length, bg: '#23465a', fg: '#f2e9d8' },
                { label: 'cash only', n: cashOnly.length, bg: '#ebe7de', fg: '#111111' },
              ]}
              sub={
                cashOnly.length > 0
                  ? kinds
                      .map((id) => [id, cashOnly.filter((p) => p.archetype === id).length, of(id).length] as const)
                      .filter(([, c]) => c > 0)
                      .map(([id, c, t]) => `${c} of ${t} ${plural(id, t)}`)
                      .join(' and ') + ' are out'
                  : undefined
              }
            />
          </Panel>
          {withPnl.length > 0 && (
            <Panel title={`Position P&L of the ${withPnl.length} holding coins · one dot each`} className="flex-[3_1_480px]">
              <div className="relative mx-2 mb-8 mt-7 border-b-[1.5px] border-hair" style={{ height: stackH }} role="img" aria-label={`Position P&L of ${withPnl.length} people, from ${Math.min(...withPnl.map((p) => p.pnl_pct)).toFixed(2)}% to ${Math.max(...withPnl.map((p) => p.pnl_pct)).toFixed(2)}%`}>
                {pnlDots.map(({ p, k }) => (
                  <span
                    key={p.code}
                    className="absolute size-3.5 rounded-full border-[1.5px] border-panel"
                    style={{ left: `calc(${px(p.pnl_pct)}% - 7px)`, bottom: k * 15, backgroundColor: archetypeHex(p.archetype) }}
                    aria-hidden
                  />
                ))}
                {pnlTicks.map((t) => (
                  <span key={t} className="num absolute -bottom-6 -translate-x-1/2 text-[11px] text-ink-faint" style={{ left: `${px(t)}%` }}>
                    {t < 0 ? '−' : ''}{Math.abs(t)}%
                  </span>
                ))}
                {coinPct !== null && (
                  <>
                    <span className="absolute -top-5 bottom-0 border-l-2 border-dashed border-ink" style={{ left: `${px(coinPct)}%` }} aria-hidden />
                    <span
                      className="num absolute -top-5 whitespace-nowrap text-[11px] text-ink"
                      style={px(coinPct) > 50 ? { right: `calc(${100 - px(coinPct)}% + 6px)` } : { left: `calc(${px(coinPct)}% + 6px)` }}
                    >
                      the coin {coinPct > 0 ? '+' : '−'}{Math.abs(coinPct).toFixed(2)}%
                    </span>
                  </>
                )}
              </div>
            </Panel>
          )}
        </div>
        <Link
          to={href('/today')}
          className="mt-6 inline-flex min-h-11 items-center rounded-full bg-ink px-5 text-[14.5px] font-semibold text-paper transition-colors hover:bg-signature"
        >
          What they did today →
        </Link>
      </Reveal>
    </div>
  )
}

export function Population() {
  const SYMBOL = useCoin().symbol
  usePageMeta('Population', 'How the KZAI crowd is made up: who holds the money, how much risk each temperament carries, who listens to whom and how they stand today.')
  const { withPop } = usePopulation()
  const people = useApi<PeopleOut>(withPop(`/crowd/people/${SYMBOL}`))
  const record = useApi<CrowdRecord>(withPop(`/crowd/record/${SYMBOL}`))
  const latest = useApi<CrowdLatest>(withPop(`/crowd/latest/${SYMBOL}`))
  const date = latest.status === 'ok' ? latest.data.run.simulation_date : null
  const day = useApi<CrowdDay>(date ? withPop(`/crowd/days/${SYMBOL}/${date}`) : null)
  const coinPct = record.status === 'ok' ? record.data.record.buy_and_hold_pct : null
  return (
    <>
      <PageHeader
        eyebrow="The population"
        title={people.status === 'ok' ? `${people.data.people.length} people this voyage.` : 'The people this voyage.'}
        lede="Six temperaments in one market. This page shows how the crowd is made up: who holds the money, how much risk each kind carries, who listens to whom and how they feel today. Who each person is stays inside the run."
      />
      <PopulationDial latest={latest} people={people} day={day} />
      <Section>
        <ApiBoundary state={people} what="the people" lines={8}>
          {(data) => <CrowdView data={data} coinPct={coinPct} />}
        </ApiBoundary>
      </Section>
    </>
  )
}
