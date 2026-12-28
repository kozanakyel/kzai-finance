import { useEffect, useState } from 'react'
import type { Coin } from '../../lib/coins'
import { ArrowRight } from 'lucide-react'
import { Container } from '../layout/Container'
import { RouteButton } from '../ui/Button'
import { empty } from '../../lib/homeRead'
import { Reveal } from '../ui/Reveal'
import { CrowdDial, GlyphIcon } from '../diagrams/CrowdDial'
import { ARCHETYPES } from '../../data/personalities'
import { SITE } from '../../data/site'
import { checked, partialText, stripText, summarize, type Snapshots } from '../../lib/homeStats'
import { pctSigned } from '../../lib/format'
import type { ApiState } from '../../hooks/useApi'
import type { CrowdDay, CrowdLatest, CrowdRecord, People, Scorecard } from '../../lib/api'
import { FollowHeadline, FollowKey, FollowNote } from '../record/FollowCompare'
import { followLines, LINE } from '../../lib/follow'

/*
 * The KZAI home page in brand v2 daylight, section by section as drawn on the
 * design canvas (board "KZAI · Daylight"): hero with the halftone ship, the
 * three-number strip, the crowd dial beside the population, the five steps,
 * and the record as two lines.
 */

const MONO = 'IBM Plex Mono, monospace'

export function HeroDaylight() {
  return (
    <section aria-labelledby="hero-h">
      <Container className="grid items-center gap-10 py-6 sm:py-10 lg:grid-cols-2">
        <div className="flex flex-col gap-6">
          <p className="eyebrow">{SITE.eyebrow}</p>
          <h1 id="hero-h" className="display m-0 text-[50px] leading-[1] tracking-[-2px] text-ink sm:text-[clamp(64px,6.2vw,90px)] sm:tracking-[-3px]">
            {SITE.slogan}
          </h1>
          <p className="max-w-[560px] text-[15px] leading-6 sm:text-lg sm:leading-7 text-ink-soft">{SITE.thesis}</p>
          <div className="flex flex-wrap gap-3">
            <RouteButton to="/today">
              See today’s run
              <ArrowRight size={16} />
            </RouteButton>
            <RouteButton to="/how-it-works" variant="ghost">
              How the simulation works
            </RouteButton>
          </div>
        </div>
        <figure className="m-0 hidden flex-col gap-2 lg:flex">
          <img
            src="/brand/kzai-ship-halftone-ink.svg"
            alt="The KZAI ship and its crew, drawn as a halftone"
            width={560}
            height={560}
            className="-mt-14 mb-[-60px] w-full max-w-[560px] self-center"
          />
          {[
            [0, 20],
            [6, 16],
            [12, 12],
            [18, 8],
            [24, 4],
            [30, 0],
          ].map(([l, r]) => (
            <div key={l} aria-hidden className="h-px bg-hair" style={{ marginLeft: `${l}%`, marginRight: `${r}%` }} />
          ))}
          <figcaption className="num pt-2.5 text-[11px] text-ink-soft">the crew · 38 simulated people · one ship</figcaption>
        </figure>
      </Container>
    </section>
  )
}

function StatCell({ label, slot, value, last = false, small = false }: { label: React.ReactNode; slot: string; value: string; last?: boolean; small?: boolean }) {
  return (
    <div className={`flex flex-col gap-2 border-hair px-5 py-7 sm:px-8 sm:py-8 lg:px-12 ${last ? '' : 'border-b md:border-b-0 md:border-r'}`}>
      <span className="label-caps text-ink-soft min-h-[42px] min-[375px]:min-h-[21px] md:min-h-[42px] xl:min-h-[21px]">{label}</span>
      <span data-stat={slot} className={`display ${small ? 'text-[clamp(19px,6vw,28px)] leading-9 md:text-[20px] lg:text-[25px] xl:text-[32px] lg:leading-10' : 'text-[clamp(24px,7vw,32px)] leading-10 sm:text-[40px] sm:leading-[44px] md:text-[24px] lg:text-[32px] xl:text-[40px]'}`}>{value}</span>
    </div>
  )
}

// Home is keyed by symbol. Keep a dated copy across route changes and failed refreshes.
const saved: Snapshots = {}
function seed(symbol: string) {
  if (typeof document === 'undefined') return
  const raw = document.getElementById('root')?.dataset.stats
  return raw ? checked(JSON.parse(decodeURIComponent(raw))[symbol]) : undefined
}

function problem(state: ApiState<unknown>) {
  if (empty(state)) return 'No records yet'
  if (state.status === 'error' || (state.status === 'ok' && state.refreshFailed)) return 'Refresh failed'
  if (state.status === 'loading' || (state.status === 'ok' && state.stale)) return 'Loading…'
}

export function StatStrip({ coin, latest, record }: { coin: Coin; latest: ApiState<CrowdLatest>; record: ApiState<CrowdRecord> }) {
  const { symbol, name } = coin
  const run = latest.status === 'ok' ? latest.data : undefined
  const history = record.status === 'ok' ? record.data : undefined
  const fresh = summarize(symbol, run, history)
  const previous = saved[symbol] ?? seed(symbol)
  const current = fresh && (!previous || fresh.date >= previous.date) ? fresh : previous
  useEffect(() => {
    if (current) saved[symbol] = current
  }, [symbol, current])
  const issue = [problem(latest), problem(record)].find(v => v && v !== 'Loading…')
  const mismatch = run && history && !fresh
  const text = current ? stripText(current) : partialText(symbol, run, history)
  if (!current) {
    if (text.date === 'Close pending' && (issue || mismatch)) text.date = issue === 'No records yet' ? 'No close yet' : 'Close unavailable'
    const waiting = mismatch ? 'Unavailable' : 'Loading…'
    if (text.trades === 'Loading…') text.trades = problem(latest) ?? waiting
    if (text.days === 'Loading…') text.days = text.returns = problem(record) ?? waiting
  }
  return (
    <section aria-label="The record in three numbers" className="border-y border-hair">
      <div className="mx-auto grid max-w-[1280px] md:grid-cols-3">
        <StatCell label={<>{name} · <span data-stat="date">{text.date}</span></>} slot="trades" value={text.trades} small />
        <StatCell label="On the record" slot="days" value={text.days} />
        <StatCell label={`The crowd vs holding ${name}`} slot="returns" value={text.returns} last />
      </div>
      {(issue || mismatch) && (
        <p role="status" className="mx-auto max-w-[1280px] px-5 pb-4 text-sm">
          {issue ?? 'Close and record could not be verified.'}
          {current && ` · Last successful close: ${current.date}`}
          {issue === 'Refresh failed' && ' · Please try again later.'}
        </p>
      )}
    </section>
  )
}

export function PopulationDial({ latest, people, day }: { latest: ApiState<CrowdLatest>; people: ApiState<People>; day: ApiState<CrowdDay> }) {
  const [focus, setFocus] = useState<string | null>(null)
  const rows = people.status === 'ok' ? people.data.people : undefined
  const dayData = day.status === 'ok' ? day.data : undefined
  const counts = ARCHETYPES.map((a) => ({ a, n: rows ? rows.filter((p) => p.archetype === a.id).length : null })).filter((c) => c.n !== 0)
  const total = rows?.length
  const peopleNotice = people.status !== 'ok' ? problem(people)
    : !total ? 'No people stored yet.' : people.refreshFailed ? `Refresh failed · Last roster: ${people.data.as_of ?? 'date unavailable'}` : null
  const dayNotice = dayData && !dayData.people.length ? 'No activity stored for this close.'
    : day.status === 'ok' && day.refreshFailed ? `Refresh failed · Last activity: ${day.data.run.simulation_date}`
    : day.status !== 'ok' ? problem(day) ?? problem(latest) : null
  return (
    <section aria-labelledby="pop-h">
      <Container className="grid items-center gap-16 py-16 sm:py-24 lg:grid-cols-2">
        <div className="flex flex-col items-center gap-4">
          {peopleNotice && <p role="status">Population · {peopleNotice}</p>}
          {dayNotice && <p role="status">Daily activity · {dayNotice}</p>}
          {!!total && <>
          <div className="w-full max-w-[560px]">
            <CrowdDial people={rows} day={dayData} focus={focus} />
          </div>
          <div className="num flex max-w-[560px] flex-wrap gap-x-[18px] gap-y-1.5 text-[11.5px] text-ink/55">
            <span>size = money held</span>
            <span>faded = asleep</span>
            <span>ring = traded</span>
            <span>solid line = post</span>
            <span>dashed = message</span>
            <span>dotted = group</span>
            <span className="text-sea">10 s loop · replays the stored day</span>
          </div>
          </>}
        </div>
        <div className="flex flex-col gap-4">
          <p className="eyebrow">The population</p>
          <h2 id="pop-h" className="display m-0 text-[48px] leading-[1] tracking-[-2px] sm:text-[72px] sm:leading-[72px]">
            {total ? `One market. ${total === 38 ? 'Thirty-eight' : total} minds.` : 'The people in this market'}
          </h2>
          {!!total && <>
          <ul role="list" aria-label="Bring one temperament forward" className="m-0 list-none p-0">
            {counts.map(({ a, n }) => {
              const on = focus === a.id
              return (
                <li key={a.id}>
                  <button
                    type="button"
                    aria-pressed={on}
                    onClick={() => setFocus(on ? null : a.id)}
                    className={`flex w-full items-center gap-3.5 border-t border-hair py-3 text-left transition-colors hover:bg-ink/[0.03] ${on ? 'bg-ink/[0.05]' : ''}`}
                  >
                    <span className="flex w-[22px] justify-center">
                      <GlyphIcon archetype={a.id} size={16} />
                    </span>
                    <span className="text-base">{a.label.replace('Investor', 'investor').replace('Trader', 'trader').replace('Seller', 'seller').replace(' / Accumulator', ' / accumulator')}</span>
                    <span className="display ml-auto text-[34px] leading-[34px]">{n ?? '—'}</span>
                  </button>
                </li>
              )
            })}
          </ul>
          <p className="num text-[11.5px] text-ink-soft">Tap a temperament to bring it forward in the dial.</p>
          </>}
        </div>
      </Container>
    </section>
  )
}

const STEPS = [
  ['Every morning, a real paper.', 'Real headlines, sorted into sections and printed before anyone decides.'],
  ['Thirty-eight people talk it over.', 'Early movers post first. Everyone else reads them and answers the same day.'],
  ['What they say is not what they do.', 'Every person reads the day and decides. The two are published side by side.'],
  ['Code does the maths.', 'Orders fill at the real close. Rules set weeks ago fire on their own.'],
  ['Every day is scored. Misses stay.', 'One run a day, appended, never rewritten. Each day is marked to the real close.'],
]

export function DaySteps() {
  return (
    <section aria-labelledby="steps-h" className="border-t border-hair">
      <Container className="flex flex-col gap-12 py-16 sm:py-24">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <h2 id="steps-h" className="display m-0 text-[48px] leading-[1] tracking-[-2px] sm:text-[80px] sm:leading-[80px] sm:tracking-[-3px]">
            How a day becomes a record
          </h2>
          <RouteButton to="/how-it-works" variant="ghost">
            The whole method
          </RouteButton>
        </div>
        <ol className="m-0 grid list-none gap-8 p-0 sm:grid-cols-2 lg:grid-cols-5">
          {STEPS.map(([t, d], i) => (
            <Reveal as="li" key={t} delay={i * 0.05} className="flex flex-col gap-3 border-t border-hair pt-5">
              <span className="label-caps text-sea">#0{i + 1}</span>
              <h3 className="m-0 text-[30px] leading-[34px] tracking-[-0.5px] sm:text-[34px] sm:leading-[38px]">{t}</h3>
              <p className="m-0 text-[15px] leading-[23px] text-ink-soft">{d}</p>
            </Reveal>
          ))}
        </ol>
      </Container>
    </section>
  )
}

function shortDay(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'short' })
}

/** The record as four lines, as on the old home page: the crowd's wallets, holding the coin, and two
 *  people who only follow the crowd's daily call. Same starting money, close to close. */
export function TwoWays({ record, score }: { record: ApiState<CrowdRecord>; score: ApiState<Scorecard> }) {
  if (record.status !== 'ok') return null
  const { record: r, equity } = record.data
  const { dates, crowd_equity: crowd, buy_and_hold_equity: hold } = equity
  const n = dates.length
  if (n < 2 || !crowd[0] || !hold[0] || r.crowd_pnl_pct === null || r.buy_and_hold_pct === null) return null
  const card = score.status === 'ok' ? (score.data.crowds.find((c) => c.population_id === r.population_id) ?? null) : null
  const lines = followLines(dates, hold, card)
  const toPct = (vs: number[]) => vs.map((v) => (v / vs[0] - 1) * 100)
  const series = [
    { key: 'up', label: 'up only', color: LINE.upOnly, values: lines ? toPct(lines.upOnly.values) : null, dash: undefined, w: 1.6 },
    { key: 'every', label: 'every call', color: LINE.every, values: lines ? toPct(lines.every.values) : null, dash: undefined, w: 1.6 },
    { key: 'crowd', label: 'crowd', color: LINE.crowd, values: toPct(crowd), dash: undefined, w: 2.2, end: r.crowd_pnl_pct },
    { key: 'hold', label: 'hold', color: LINE.hold, values: toPct(hold), dash: '3 3', w: 1.2 },
  ].filter((x) => x.values !== null) as { key: string; label: string; color: string; values: number[]; dash?: string; w: number; end?: number }[]
  const all = series.flatMap((x) => x.values)
  const W = 860
  const H = 440
  const L = 52
  const R = 712
  const T = 16
  const B = 390
  const lo = Math.floor(Math.min(...all, 0) / 10) * 10
  const hi = Math.max(0, Math.ceil(Math.max(...all) / 10) * 10)
  const x = (i: number) => L + ((R - L) * i) / (n - 1)
  const y = (v: number) => T + ((hi - v) / (hi - lo || 1)) * (B - T)
  const path = (vs: number[]) => vs.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')
  const ticks: number[] = []
  for (let v = hi; v >= lo; v -= 10) ticks.push(v)
  const xt = [0, Math.round((n - 1) / 3), Math.round(((n - 1) * 2) / 3), n - 1]
  // end labels, pushed apart so they never overlap
  const ends = series.map((s) => ({ s, y: y(s.values[n - 1]) })).sort((a, b) => a.y - b.y)
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 16) ends[i].y = ends[i - 1].y + 16
  const people = r.cohorts.reduce((sum, c) => sum + c.n_personas, 0) || null
  return (
    <section aria-labelledby="two-h" className="border-t border-hair">
      <Container className="flex flex-col gap-8 py-16 sm:py-24">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <h2 id="two-h" className="display m-0 text-[44px] leading-[1] tracking-[-2px] sm:text-[72px] sm:leading-[72px]">
            Same {n} days, {lines ? 'four' : 'two'} ways
          </h2>
          <span className="num text-xs text-ink-soft">
            {shortDay(dates[0])} → {shortDay(dates[n - 1])} · from the same starting money
          </span>
        </div>
        <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
          <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img" aria-label={series.map((s) => `${s.label} ${pctSigned(s.values[n - 1])}`).join(', ')}>
            {ticks.map((v) => (
              <g key={v}>
                <line x1={L} x2={R} y1={y(v)} y2={y(v)} stroke={v === 0 ? 'rgba(17,17,17,0.3)' : 'rgba(17,17,17,0.08)'} />
                <text x={L - 10} y={y(v) + 4} textAnchor="end" fontFamily={MONO} fontSize={11} fill="#5C564E">
                  {v}%
                </text>
              </g>
            ))}
            {xt.map((i) => (
              <text key={i} x={x(i)} y={B + 24} textAnchor="middle" fontFamily={MONO} fontSize={11} fill="#5C564E">
                {shortDay(dates[i])}
              </text>
            ))}
            {series.map((s) => (
              <path key={s.key} d={path(s.values)} fill="none" stroke={s.color} strokeWidth={s.w} strokeDasharray={s.dash} strokeLinejoin="round" />
            ))}
            {ends.map(({ s, y: ly }) => (
              <text key={s.key} x={R + 10} y={ly + 4} fontFamily={MONO} fontSize={12} fill={s.color}>
                {s.label} {pctSigned(s.end ?? s.values[n - 1], 1)}
              </text>
            ))}
          </svg>
          <div className="flex flex-col gap-5">
            {lines && <FollowHeadline lines={lines} holdPct={r.buy_and_hold_pct} />}
            {lines && <FollowKey lines={lines} crowdPct={r.crowd_pnl_pct} holdPct={r.buy_and_hold_pct} people={people} />}
          </div>
        </div>
        {lines && <FollowNote days={n} live={null} holdPct={r.buy_and_hold_pct} shaded={false} />}
        <RouteButton to="/record" variant="ghost" className="self-start">
          Every day on the record
        </RouteButton>
      </Container>
    </section>
  )
}
