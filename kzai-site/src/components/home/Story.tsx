import { useState, type ReactNode } from 'react'
import { ArrowRight, FileText, Minus, Plus } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Container } from '../layout/Container'
import { RouteButton } from '../ui/Button'
import { CallLegend, CallStrip } from '../ui/CallStrip'
import { FollowCompare } from '../record/FollowCompare'
import { LINE, followLines, pctOf } from '../../lib/follow'
import { Reveal } from '../ui/Reveal'
import { ARCHETYPES, archetypeHex, archetypeInk } from '../../data/personalities'
import { PAPERS } from '../../data/paper'
import { SITE } from '../../data/site'
import type { ApiState } from '../../hooks/useApi'
import type { CrowdDay, CrowdRecord, Newspaper, People, Scorecard } from '../../lib/api'
import { MORNING_PAPER_SINCE, NEWSPAPER_SECTIONS } from '../../lib/api'
import { pctSigned, usd, usdSigned } from '../../lib/format'
import { citationsBySection, quoters, readersSummary, splitSection } from '../../lib/newspaper'
import { dayLine } from '../today/DayLine'

/*
 * The home page below the hero: one day told as a story with the real
 * pieces, the honest finding said plainly, who is in the crowd, the papers,
 * first questions and three ways in. Every number comes from the API.
 */

const ONES = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen']
const TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']
const words = (n: number) => (n < 20 ? ONES[n] : n < 100 ? TENS[Math.floor(n / 10)] + (n % 10 ? `-${ONES[n % 10]}` : '') : String(n))
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

function longDate(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
}
function shortDay(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' })
}

function Eyebrow({ children, tone = 'text-sea' }: { children: ReactNode; tone?: string }) {
  return <p className={`num text-[13px] uppercase tracking-[0.08em] ${tone}`}>{children}</p>
}

function Band({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <section className={`py-16 sm:py-24 ${className}`}>
      <Container>{children}</Container>
    </section>
  )
}

function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`flex min-w-0 flex-col gap-3 rounded-[18px] border-[1.5px] border-line bg-panel p-5 sm:p-6 ${className}`}>{children}</div>
}

function TextLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link to={to} className="num inline-flex items-center gap-1.5 text-[13px] font-semibold text-signature underline-offset-4 hover:underline">
      {children}
      <ArrowRight size={14} aria-hidden />
    </Link>
  )
}

/** A bar of counts with the numbers inside and the labels in a legend
 *  under it, so no label is cut on a phone. */
function Split({ parts, total }: { parts: { label: string; n: number; bg: string; fg: string }[]; total: number }) {
  const shown = parts.filter((p) => p.n > 0)
  return (
    <div className="flex flex-col gap-2">
      <span className="flex h-[34px] overflow-hidden rounded-lg">
        {shown.map((p) => (
          <span
            key={p.label}
            className="num flex items-center justify-center overflow-hidden whitespace-nowrap text-xs font-semibold"
            style={{ width: `${(p.n / total) * 100}%`, backgroundColor: p.bg, color: p.fg }}
          >
            {p.n / total >= 0.05 ? p.n : ''}
          </span>
        ))}
      </span>
      <span className="flex flex-wrap gap-x-4 gap-y-1">
        {shown.map((p) => (
          <span key={p.label} className="inline-flex items-center gap-1.5 text-[13px] text-ink-dim">
            <span className="size-2.5 shrink-0 rounded-sm border border-line" style={{ backgroundColor: p.bg }} aria-hidden />
            {p.label} <b className="num font-semibold text-ink">{p.n}</b>
          </span>
        ))}
      </span>
    </div>
  )
}

/* ---------- yesterday, in one line ---------- */

export function YesterdayBand({ day, record }: { day: ApiState<CrowdDay>; record: ApiState<CrowdRecord> }) {
  if (day.status !== 'ok') return null
  const d = day.data
  const r = readersSummary(d)
  const share = (k: number) => `${r.n ? (k / r.n) * 100 : 0}%`
  const rec = record.status === 'ok' ? record.data.record : null
  return (
    <section className="pb-6">
      <Container>
        <Reveal>
          <Eyebrow>Yesterday, in one line</Eyebrow>
          <div className="mt-3.5 flex flex-col gap-6 rounded-[22px] bg-sea p-6 text-paper sm:p-9">
            <div className="flex flex-wrap items-center gap-7">
              <div className="flex flex-[1_1_440px] flex-col gap-2.5">
                <p className="num text-[11.5px] uppercase tracking-[0.08em] text-saffron">
                  {shortDay(d.run.simulation_date)} · {r.n} people · Bitcoin closed at {usd(d.run.close)}
                </p>
                <p className="font-display text-[26px] font-semibold leading-[1.12] sm:text-[40px]">{dayLine(d)}</p>
              </div>
              <div className="flex flex-[1_1_320px] flex-col gap-3.5">
                <div>
                  <p className="text-[13px] text-paper-dim">
                    What they said · bearish {r.bearish} · bullish {r.bullish} · unclear {r.unclear}
                  </p>
                  <span className="mt-1.5 flex h-3 overflow-hidden rounded-full bg-[#3a5d70]">
                    <span className="bg-terracotta" style={{ width: share(r.bearish) }} />
                    <span className="bg-paper" style={{ width: share(r.bullish) }} />
                  </span>
                </div>
                <div>
                  <p className="text-[13px] text-paper-dim">
                    What they did · sold {r.sold} · bought {r.bought} · held {r.held}
                  </p>
                  <span className="mt-1.5 flex h-3 overflow-hidden rounded-full bg-[#3a5d70]">
                    <span className="bg-terracotta" style={{ width: share(r.sold) }} />
                    <span className="bg-paper" style={{ width: share(r.bought) }} />
                  </span>
                </div>
              </div>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-4 border-t border-[#3a5d70] pt-5">
              {rec && (
                <p className="text-[15px] text-paper-dim">
                  {rec.n_days_scored} days on the record · the crowd <b className="text-paper">{pctSigned(rec.crowd_pnl_pct)}</b> · holding
                  Bitcoin <b className="text-paper">{pctSigned(rec.buy_and_hold_pct)}</b>
                </p>
              )}
              <div className="flex flex-wrap gap-2.5">
                <RouteButton to="/today" variant="light">
                  See the whole day <ArrowRight size={16} />
                </RouteButton>
                <RouteButton to="/record" variant="ghostLight">
                  The record
                </RouteButton>
              </div>
            </div>
          </div>
        </Reveal>
      </Container>
    </section>
  )
}

/* ---------- the five-step tour ---------- */

function Step({ n, title, text, cta, to, flip = false, children }: { n: number; title: string; text: string; cta: string; to: string; flip?: boolean; children: ReactNode }) {
  return (
    <Reveal className={`flex flex-wrap items-center gap-x-14 gap-y-8 py-7 ${flip ? 'flex-row-reverse' : ''}`}>
      <div className="flex flex-[1_1_340px] flex-col gap-3.5">
        <span className="num text-[13px] font-semibold text-signature">{String(n).padStart(2, '0')}</span>
        <h3 className="font-display text-[26px] font-semibold leading-[1.08] text-ink sm:text-[36px]">{title}</h3>
        <p className="max-w-md text-[16.5px] leading-relaxed text-ink-dim">{text}</p>
        <TextLink to={to}>{cta}</TextLink>
      </div>
      <div className="min-w-0 flex-[1.3_1_400px]">{children}</div>
    </Reveal>
  )
}

function PaperCard({ day, paper, dates }: { day: CrowdDay; paper: Newspaper; dates: string[] }) {
  const cites = citationsBySection(day)
  const order = NEWSPAPER_SECTIONS.map((s) => s.id)
  const ranked = Object.entries(paper.digest)
    .filter(([, text]) => !!text)
    .map(([id, text]) => {
      const h = paper.headlines?.[id]
      return { id, headline: h?.headline ?? splitSection(text as string).headline, deck: h?.deck ?? null, n: quoters(cites.get(id)).length }
    })
    .sort((a, b) => b.n - a.n || order.indexOf(a.id) - order.indexOf(b.id))
  const lead = ranked[0]
  if (!lead) return null
  const label = (id: string) => NEWSPAPER_SECTIONS.find((s) => s.id === id)?.label ?? id
  const morning = paper.date >= MORNING_PAPER_SINCE
  const no = morning ? dates.filter((d) => d >= MORNING_PAPER_SINCE).indexOf(paper.date) + 1 : 0
  return (
    <div className="flex flex-col gap-3.5 rounded-md border-2 border-ink bg-[#fbf7ee] p-5 shadow-[8px_8px_0_#e9dfcb] sm:p-6">
      <div className="num flex flex-wrap justify-between gap-2 border-b border-ink pb-2 text-[10.5px] uppercase tracking-[0.08em] text-ink-faint">
        <span>{no > 0 ? `No. ${no}` : 'Wire briefing'}</span>
        <span>{longDate(paper.date)}</span>
        <span>Bitcoin desk</span>
      </div>
      <p className="text-center font-display text-[30px] font-bold leading-none text-ink sm:text-[40px]">
        {morning ? (
          <>
            <span className="mr-[0.2em] font-normal italic">The</span>Morning Paper
          </>
        ) : (
          'Wire briefing'
        )}
      </p>
      <div className="flex flex-wrap gap-4 border-t-[3px] border-double border-ink pt-3">
        <div className="flex flex-[2_1_240px] flex-col gap-1.5">
          <span className="num text-[10.5px] font-semibold uppercase tracking-[0.06em] text-signature">
            {label(lead.id)}
            {lead.n > 0 && ` · quoted by ${lead.n} ${lead.n === 1 ? 'reader' : 'readers'}`}
          </span>
          <span className="font-display text-[23px] font-bold leading-[1.12] text-ink">{lead.headline}</span>
          {lead.deck && <span className="text-[13.5px] leading-snug text-ink-dim">{lead.deck}</span>}
        </div>
        <div className="flex flex-[1_1_170px] flex-col gap-2.5 border-l border-line pl-4">
          {ranked.slice(1, 4).map((s) => (
            <span key={s.id} className="font-display text-[15px] font-semibold leading-snug text-ink">
              {s.headline}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

function TalkCard({ day }: { day: CrowdDay }) {
  const r = readersSummary(day)
  const m = day.messages
  const groups = [...new Set(m.filter((x) => x.round === 'evening' && x.kind === 'group' && x.to).map((x) => x.to as string))]
  const channels = [
    { label: 'Round A', sub: 'early movers, first', n: m.filter((x) => x.round === 'A').length },
    { label: 'Round B', sub: 'everyone else awake', n: m.filter((x) => x.round === 'B').length },
    ...groups.map((g) => ({ label: `# ${g}`, sub: 'evening group', n: m.filter((x) => x.kind === 'group' && x.to === g).length })),
  ].filter((c) => c.n > 0)
  return (
    <Card>
      <div className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1">
        <span className="font-display text-[30px] font-semibold text-ink">{m.length} messages</span>
        <span className="num text-[12.5px] text-ink-faint">
          from {r.spoke} of {r.n} people · one day
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {channels.map((c, i) => (
          <div key={c.label} className={`flex flex-col gap-0.5 rounded-[10px] px-3 py-2.5 ${i === 0 ? 'bg-ink text-paper' : 'bg-bg text-ink'}`}>
            <span className="text-sm font-semibold">{c.label}</span>
            <span className="text-xs opacity-75">
              {c.sub} · {c.n}
            </span>
          </div>
        ))}
      </div>
      <span className="text-[13px] text-ink-faint">Words are published beside the money and never counted as money.</span>
    </Card>
  )
}

function SaidDidCard({ day }: { day: CrowdDay }) {
  const r = readersSummary(day)
  const reads = r.bearish + r.bullish + r.unclear
  return (
    <Card>
      <div className="flex flex-col gap-1.5">
        <span className="text-sm font-semibold text-ink">What they said they expect · {reads} who wrote a read</span>
        <Split
          total={Math.max(1, reads)}
          parts={[
            { label: 'down', n: r.bearish, bg: '#c2552b', fg: '#f2e9d8' },
            { label: 'up', n: r.bullish, bg: '#23465a', fg: '#f2e9d8' },
            { label: 'unclear', n: r.unclear, bg: '#e9dfcb', fg: '#17120e' },
          ]}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <span className="text-sm font-semibold text-ink">What they did with their wallets · {r.n}</span>
        <Split
          total={Math.max(1, r.n)}
          parts={[
            { label: 'sold', n: r.sold, bg: '#c2552b', fg: '#f2e9d8' },
            { label: 'bought', n: r.bought, bg: '#23465a', fg: '#f2e9d8' },
            { label: 'held', n: r.held, bg: '#e9dfcb', fg: '#17120e' },
            { label: 'asleep', n: r.asleep, bg: '#f7f0e2', fg: '#6b5f53' },
          ]}
        />
      </div>
      <span className="text-[13px] text-ink-faint">
        {r.bearish >= r.bullish ? `${cap(words(r.bearish))} expected the price to fall` : `${cap(words(r.bullish))} expected it to rise`}.{' '}
        {r.sold > 0 ? `${cap(words(r.sold))} sold${r.soldByRule ? `; ${words(r.soldByRule)} of those were rules set beforehand` : ''}.` : 'Nobody sold.'}
      </span>
    </Card>
  )
}

const SOURCE_LABEL: Record<string, string> = { decision: 'their judgement', reflex: 'a stop or target they set', schedule: 'a schedule' }
const SOURCE_BG: Record<string, string> = { decision: '#17120e', reflex: '#a8441f', schedule: '#6e7238' }

function LedgerCard({ day }: { day: CrowdDay }) {
  const run = day.run
  const orders = day.people.filter((p) => p.action === 'BUY' || p.action === 'SELL')
  const bySource = new Map<string, number>()
  for (const p of orders) bySource.set(p.order_source, (bySource.get(p.order_source) ?? 0) + 1)
  const tiles: [string, string][] = [
    ['sold', usd(run.sell_usd)],
    ['bought', usd(run.buy_usd)],
    ['net flow', usdSigned(run.net_flow_usd)],
    ['of equity', pctSigned(run.flow_ratio * 100)],
  ]
  return (
    <Card>
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        {tiles.map(([k, v]) => (
          <div key={k} className="flex flex-col gap-0.5 rounded-[10px] bg-bg p-3">
            <span className="num text-[10.5px] uppercase tracking-[0.06em] text-ink-faint">{k}</span>
            <span className="font-display text-[20px] font-semibold text-ink sm:text-[22px]">{v}</span>
          </div>
        ))}
      </div>
      {orders.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <span className="text-sm font-semibold text-ink">
            {orders.length} {orders.length === 1 ? 'order' : 'orders'} · why they were placed
          </span>
          <Split
            total={orders.length}
            parts={[...bySource.entries()].map(([k, n]) => ({ label: SOURCE_LABEL[k] ?? k, n, bg: SOURCE_BG[k] ?? '#6b5f53', fg: '#f2e9d8' }))}
          />
        </div>
      )}
      <span className="text-[13px] text-ink-faint">
        Orders fill at the real close. The verdict, {run.verdict}, comes from the money, not from what anyone said.
      </span>
    </Card>
  )
}

function RecordCard({ record, score }: { record: CrowdRecord; score: ApiState<Scorecard> }) {
  const { record: r, equity } = record
  const n = equity.dates.length
  if (n < 2) return null
  const card = score.status === 'ok' ? (score.data.crowds.find((c) => c.population_id === r.population_id) ?? null) : null
  const lines = followLines(equity.dates, equity.buy_and_hold_equity, card)
  const asPct = (vs: number[]) => vs.map((v) => (vs[0] ? (v / vs[0] - 1) * 100 : 0))
  const series = [
    { key: 'hold', color: LINE.hold, width: 2.5, values: asPct(equity.buy_and_hold_equity), label: r.buy_and_hold_pct },
    ...(lines ? [{ key: 'every', color: LINE.every, width: 3, values: asPct(lines.every.values), label: pctOf(lines.every.values) }] : []),
    { key: 'crowd', color: LINE.crowd, width: 3, values: asPct(equity.crowd_equity), label: r.crowd_pnl_pct },
    ...(lines ? [{ key: 'up', color: LINE.upOnly, width: 4, values: asPct(lines.upOnly.values), label: pctOf(lines.upOnly.values) }] : []),
  ]
  const W = 540
  const H = 300
  const all = series.flatMap((s) => s.values)
  const lo = Math.min(...all, 0)
  const hi = Math.max(...all, 0) + 0.5
  const x = (i: number) => 8 + ((W - 104) * i) / (n - 1)
  const y = (v: number) => 12 + ((H - 36) * (hi - v)) / (hi - lo || 1)
  const pts = (vs: number[]) => vs.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`)
  const step = (hi - lo) > 24 ? 10 : 5
  const ticks: number[] = []
  for (let t = 0; t >= lo; t -= step) ticks.push(t)
  for (let t = step; t <= hi; t += step) ticks.push(t)
  // End pills: keep them at least 24px apart so they never overlap.
  const ends = series
    .map((s) => ({ ...s, y: y(s.values[n - 1]) }))
    .sort((a, b) => a.y - b.y)
  for (let i = 1; i < ends.length; i++) ends[i].y = Math.max(ends[i].y, ends[i - 1].y + 28)
  const upLine = series.find((s) => s.key === 'up')
  const holdLine = series[0]
  return (
    <Card className="gap-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-5 gap-y-1">
        <span className="num text-[11.5px] uppercase tracking-[0.08em] text-ink-faint">
          Same {n} days, {series.length === 4 ? 'four' : 'two'} ways
        </span>
        <span className="num text-[11.5px] text-ink-faint">
          {shortDay(equity.dates[0])} → {shortDay(equity.dates[n - 1])}
        </span>
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="h-auto w-full"
        role="img"
        aria-label={`${series.length} lines over ${n} days, ending at ${series.map((s) => `${s.key} ${pctSigned(s.label, 1)}`).join(', ')}`}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={8} x2={W - 96} y1={y(t)} y2={y(t)} stroke="#d8cdb8" />
            <text x={W - 92} y={y(t) + 4} fontSize={12} fill="#6b5f53" fontFamily="IBM Plex Mono, monospace">
              {t === 0 ? '0%' : `${t > 0 ? '+' : '−'}${Math.abs(t)}%`}
            </text>
          </g>
        ))}
        {upLine && <polygon points={[...pts(upLine.values), ...pts(holdLine.values).reverse()].join(' ')} fill={LINE.upOnly} opacity={0.1} />}
        {series.map((s) => (
          <polyline key={s.key} points={pts(s.values).join(' ')} fill="none" stroke={s.color} strokeWidth={s.width} strokeLinejoin="round" strokeLinecap="round" />
        ))}
        {series.map((s) => (
          <circle key={s.key} cx={x(n - 1)} cy={y(s.values[n - 1])} r={4.5} fill={s.color} />
        ))}
        {ends.map((s) => (
          <g key={s.key}>
            <rect x={x(n - 1) + 8} y={s.y - 13} width={68} height={26} rx={13} fill={s.color} />
            <text x={x(n - 1) + 42} y={s.y + 5} textAnchor="middle" fontSize={14} fontWeight={600} fill="#fff" fontFamily="IBM Plex Mono, monospace">
              {pctSigned(s.label, 1)}
            </text>
          </g>
        ))}
      </svg>
      {lines && r.crowd_pnl_pct !== null && r.buy_and_hold_pct !== null ? (
        <FollowCompare
          lines={lines}
          crowdPct={r.crowd_pnl_pct}
          holdPct={r.buy_and_hold_pct}
          replayed={card ? (card.mode_counts.replay ?? 0) : null}
          startLabel={shortDay(equity.dates[0]).replace(/^\w+ /, '')}
        />
      ) : (
        <div className="num flex flex-wrap gap-x-4 gap-y-1 text-[12.5px] text-ink">
          <span>
            <b className="text-signature">crowd</b> {pctSigned(r.crowd_pnl_pct)}
          </span>
          <span>
            <b>holding</b> {pctSigned(r.buy_and_hold_pct)}
          </span>
          <span className="text-ink-faint">{r.n_days_scored} days</span>
        </div>
      )}
    </Card>
  )
}


export function DayTour({ day, paper, record, score }: { day: ApiState<CrowdDay>; paper: ApiState<Newspaper>; record: ApiState<CrowdRecord>; score: ApiState<Scorecard> }) {
  if (day.status !== 'ok') return null
  const d = day.data
  const r = readersSummary(d)
  const dates = record.status === 'ok' ? record.data.equity.dates : []
  return (
    <Band className="border-t border-line">
      <Reveal>
        <Eyebrow>How a day becomes a record</Eyebrow>
        <h2 className="mt-3 font-display text-[32px] font-semibold leading-[1.05] text-ink sm:text-[52px]">
          One market. {cap(words(r.n))} minds. One record.
        </h2>
      </Reveal>
      <div className="mt-6 flex flex-col">
        {paper.status === 'ok' && (
          <Step n={1} title="Every morning, a real paper." text="Real headlines, sorted into sections and printed before anyone decides. Each person reads the sections their temperament cares about, in full or by headline." cta="Read the paper they read" to="/newspaper">
            <PaperCard day={d} paper={paper.data} dates={dates} />
          </Step>
        )}
        <Step n={2} flip title={`${cap(words(r.n))} people talk it over.`} text="Early movers post first. Everyone else reads them and answers the same day. After the close, the evening groups write tomorrow’s feed." cta="See the day’s conversation" to="/today">
          <TalkCard day={d} />
        </Step>
        <Step n={3} title="What they say is not what they do." text="Every person reads the day and every person decides. The two are published side by side and never merged into one call." cta="Said vs did, day by day" to="/today">
          <SaidDidCard day={d} />
        </Step>
        <Step n={4} flip title="Code does the maths." text="Orders fill at the real close. Rules people set weeks ago fire on their own, and the page says which order came from where." cta="What the ledger filled" to="/today">
          <LedgerCard day={d} />
        </Step>
        {record.status === 'ok' && (
          <Step
            n={5}
            title="Every day is scored. Misses stay."
            text="One run a day, appended, never rewritten. Each day is marked to the real close that followed, and the misses stay in the record. The red line is the crowd’s own money. The green and blue lines are two people who never think for themselves and only act on the crowd’s daily call, each with one simple rule."
            cta="The full record"
            to="/record"
          >
            <RecordCard record={record.data} score={score} />
          </Step>
        )}
      </div>
    </Band>
  )
}

/* ---------- the honest number ---------- */

export function HonestNumber({ record, score }: { record: ApiState<CrowdRecord>; score: ApiState<Scorecard> }) {
  if (record.status !== 'ok' || score.status !== 'ok') return null
  const r = record.data.record
  const c = score.data.crowds.find((x) => x.population_id === r.population_id)
  if (!c || c.directional.n === 0 || r.crowd_pnl_pct === null || r.buy_and_hold_pct === null) return null
  const d = c.directional
  const crowd = r.crowd_pnl_pct
  const hold = r.buy_and_hold_pct
  const times = `${d.hits} time${d.hits === 1 ? '' : 's'} in ${d.n}`
  const title = `Right ${times}, and still ${crowd < 0 ? 'down' : 'up'}.`
  const verb = (v: number) => (v < 0 ? 'lost' : 'made')
  return (
    <section className="bg-ink py-16 text-paper sm:py-24">
      <Container>
        <Reveal className="flex flex-wrap items-center gap-x-14 gap-y-8">
          <div className="flex min-w-0 flex-[1_1_420px] flex-col gap-4">
            <Eyebrow tone="text-saffron">The honest number</Eyebrow>
            <h2 className="font-display text-[34px] font-semibold leading-[1.04] text-paper sm:text-[56px]">{title}</h2>
            <p className="max-w-xl text-[17px] leading-relaxed text-paper-dim">
              When the crowd picks a side, the next close has gone its way {times}. Over its {r.n_days_scored} days on the record it {verb(crowd)}{' '}
              {Math.abs(crowd).toFixed(1)}% while simply holding Bitcoin {verb(hold)} {Math.abs(hold).toFixed(1)}%. Days it says “neutral” are not counted. We
              print all of it.
            </p>
            <Link to="/record" className="num inline-flex min-h-11 items-center gap-1.5 self-start text-[13px] font-semibold text-saffron hover:underline">
              Every day on the record <ArrowRight size={14} aria-hidden />
            </Link>
          </div>
          <div className="flex min-w-0 flex-[1_1_360px] flex-col gap-3">
            <div className="flex flex-col gap-2.5 rounded-[14px] border border-[#3a322a] bg-[#241d17] p-4 sm:p-5">
              <span className="num text-[11px] uppercase tracking-[0.08em] text-saffron">every call, oldest first</span>
              <CallStrip days={c.days} size={22} />
              <CallLegend dark />
            </div>
            <div className="grid grid-cols-2 gap-3">
              {[
                ['its calls', `${d.hits}/${d.n}`, 'right at the next close'],
                ['said nothing', `${c.neutral.n} day${c.neutral.n === 1 ? '' : 's'}`, 'not counted'],
                ['the crowd', pctSigned(crowd, 1), 'net of deposits'],
                ['holding', pctSigned(hold, 1), `the same ${r.n_days_scored} days`],
              ].map(([k, v, s]) => (
                <div key={k} className="flex flex-col gap-1 rounded-[14px] border border-[#3a322a] bg-[#241d17] p-4 sm:p-5">
                  <span className="num text-[11px] uppercase tracking-[0.08em] text-saffron">{k}</span>
                  <span className="font-display text-[30px] font-semibold leading-none text-paper sm:text-[36px]">{v}</span>
                  <span className="text-[12.5px] text-paper-dim">{s}</span>
                </div>
              ))}
            </div>
          </div>
        </Reveal>
      </Container>
    </section>
  )
}

/* ---------- who is in the crowd ---------- */

const MONEY_ORDER = ['whale_accumulator', 'methodical_investor', 'cautious_investor', 'fomo_trader', 'speculator', 'panic_seller']
const PLURAL: Record<string, string> = {
  whale_accumulator: 'whales',
  methodical_investor: 'methodical investors',
  cautious_investor: 'cautious investors',
  fomo_trader: 'FOMO traders',
  speculator: 'speculators',
  panic_seller: 'panic sellers',
}

function Stack({ label, values, total }: { label: string; values: [string, number][]; total: number }) {
  return (
    <div className="flex flex-col gap-2">
      <span className="text-[13px] text-ink-dim">{label}</span>
      <span className="flex h-[34px] overflow-hidden rounded-[9px]">
        {values.map(([id, v]) => {
          const w = total > 0 ? (v / total) * 100 : 0
          return (
            <span
              key={id}
              className="num flex items-center justify-center overflow-hidden border-r-2 border-panel text-[11.5px] font-semibold last:border-r-0"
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

export function CrowdTeaser({ people }: { people: ApiState<People> }) {
  if (people.status !== 'ok') return null
  const ps = people.data.people
  const n = ps.length
  const kinds = [...MONEY_ORDER.filter((id) => ps.some((p) => p.archetype === id)), ...[...new Set(ps.map((p) => p.archetype))].filter((id) => !MONEY_ORDER.includes(id))]
  const heads = kinds.map((id) => [id, ps.filter((p) => p.archetype === id).length] as [string, number])
  const money = kinds.map((id) => [id, ps.filter((p) => p.archetype === id).reduce((s, p) => s + (p.equity_usd ?? 0), 0)] as [string, number])
  const total = money.reduce((s, [, v]) => s + v, 0)
  const lead = kinds
    .map((id, i) => ({ id, h: heads[i][1] / n, m: total ? money[i][1] / total : 0, k: heads[i][1] }))
    .sort((a, b) => b.m - b.h - (a.m - a.h))[0]
  return (
    <Band className="border-t border-line">
      <Reveal className="flex flex-col gap-3">
        <Eyebrow>Who is in the crowd</Eyebrow>
        <h2 className="font-display text-[30px] font-semibold leading-[1.06] text-ink sm:text-[48px]">
          {cap(words(lead.k))} {lead.k === 1 ? PLURAL[lead.id]?.replace(/s$/, '') : PLURAL[lead.id] ?? lead.id} {lead.k === 1 ? 'is' : 'are'} {(lead.h * 100).toFixed(0)}% of the people and{' '}
          {(lead.m * 100).toFixed(0)}% of the money.
        </h2>
        <p className="max-w-2xl text-[17px] leading-relaxed text-ink-dim">
          {cap(words(kinds.length))} temperaments, written once and then left to live. Most of them sit still most days; a few large wallets can move the whole flow.
        </p>
      </Reveal>
      <Reveal>
        <Card className="mt-6">
          <Stack label={`By head · ${n} people`} values={heads} total={n} />
          <Stack label={`By money · ${usd(total)}`} values={money} total={total} />
        </Card>
      </Reveal>
      <div className="mt-4 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
        {kinds.map((id, i) => {
          const a = ARCHETYPES.find((x) => x.id === id)
          if (!a) return null
          return (
            <Reveal key={id} delay={i * 0.04}>
              <Card className="h-full">
                <div className="flex items-center gap-2">
                  <span className="size-3.5 rounded-full" style={{ backgroundColor: archetypeHex(id) }} aria-hidden />
                  <span className="text-[14.5px] font-semibold text-ink">{a.label}</span>
                  <span className="num ml-auto text-xs text-ink-faint">{heads[i][1]}</span>
                </div>
                <p className="font-display text-[19px] leading-snug text-ink">“{a.innerVoice}”</p>
              </Card>
            </Reveal>
          )
        })}
      </div>
      <div className="mt-6">
        <TextLink to="/population">How the crowd is made up</TextLink>
      </div>
    </Band>
  )
}

/* ---------- research ---------- */

export function ResearchRow() {
  return (
    <Band className="border-t border-line">
      <Reveal>
        <Eyebrow>Research and method</Eyebrow>
        <h2 className="mt-3 font-display text-[30px] font-semibold leading-[1.06] text-ink sm:text-[48px]">We publish the versions that lost too.</h2>
      </Reveal>
      <div className="mt-7 grid gap-3.5 lg:grid-cols-3">
        {PAPERS.map((p, i) => (
          <Reveal key={p.id} delay={i * 0.05}>
            <Card className="h-full">
              <span className="num text-[11.5px] uppercase tracking-[0.06em] text-ink-faint">
                {p.system} · {p.publishedOn}
              </span>
              <span className="font-display text-[20px] font-semibold leading-snug text-ink">{p.title}</span>
              <div className="mt-auto flex flex-col gap-0.5 border-t border-line pt-3">
                <span className="font-display text-[28px] font-semibold text-ink">{p.headline[0].stat}</span>
                <span className="text-[12.5px] text-ink-faint">{p.headline[0].label}</span>
              </div>
              <a href={p.pdfUrl} target="_blank" rel="noopener noreferrer" className="num inline-flex items-center gap-1.5 text-[13px] font-semibold text-signature hover:underline">
                <FileText size={14} aria-hidden /> Read the paper (PDF)
              </a>
            </Card>
          </Reveal>
        ))}
      </div>
      <p className="num mt-6 text-[13px] leading-relaxed text-ink-dim">
        Append-only · no backfill · a missing input is n/a, never zero · every rate with its n ·{' '}
        <Link to="/research" className="font-semibold text-signature hover:underline">
          all research
        </Link>
      </p>
    </Band>
  )
}

/* ---------- the family, in one row ---------- */

const FAMILY = [
  { name: 'KZAI', role: 'The ship and its people', status: 'live', body: 'The population layer. Live in the Bitcoin arena; Ethereum, Starknet and TIA next.', mark: '/brand/crew-full-icon-circle-sea.svg' },
  { name: 'Kirke', role: 'The counsellor', status: 'beta', body: 'A separate project: a personal research agent that reads KZAI’s record as one source among many.', mark: '/brand/kirke-full-icon-circle.svg', href: SITE.kirkeUrl },
  { name: 'Tiresias', role: 'The seer', status: 'next', body: 'An independent evaluator that scores agents from outside, so no one marks their own work.', mark: '/brand/tiresias-full-icon-circle.svg' },
] as const

export function FamilyRow() {
  return (
    <section className="border-t border-line py-14 sm:py-20">
      <Container>
        <Reveal>
          <Eyebrow>From the Odyssey</Eyebrow>
          <h2 className="mt-3 font-display text-[26px] font-semibold leading-tight text-ink sm:text-[36px]">A ship’s company, a counsellor and a seer.</h2>
        </Reveal>
        <div className="mt-6 grid gap-2 md:grid-cols-3">
          {FAMILY.map((f, i) => (
            <Reveal key={f.name} delay={i * 0.05} className={`flex gap-4 border-l-[3px] px-5 py-4 ${i === 0 ? 'border-ink' : 'border-line'}`}>
              <img src={f.mark} alt="" width={44} height={44} className="size-11 shrink-0" />
              <div className="flex flex-col gap-1">
                <span className="flex items-baseline gap-2.5">
                  <span className="font-display text-[22px] font-semibold text-ink">{f.name}</span>
                  <span className="num text-[11px] uppercase tracking-[0.06em] text-signature">{f.status}</span>
                </span>
                <span className="text-[13px] text-ink-faint">{f.role}</span>
                <span className="text-[14.5px] leading-relaxed text-ink-dim">{f.body}</span>
                {'href' in f && (
                  <a href={f.href} target="_blank" rel="noopener noreferrer" className="num text-[13px] font-semibold text-signature hover:underline">
                    kirkeai.org
                  </a>
                )}
              </div>
            </Reveal>
          ))}
        </div>
      </Container>
    </section>
  )
}

/* ---------- first questions ---------- */

const FAQ = [
  ['Is this a trading signal?', 'No. KZAI publishes what a simulated crowd did and how it scored. Its own record prints how often the crowd’s daily call was right, neutral days left out, beside the money against simply holding.'],
  ['Are the people real?', 'No. They are AI agents. Each one is written once, with a temperament, a wallet and limits of its own, and then lives day by day with a memory of what happened.'],
  ['Is the news real?', 'Yes. Each morning’s paper is built from real headlines of that day. Nobody sees tomorrow’s news, and a past day replays the paper stored on that day.'],
  ['Is the money real?', 'No. Wallets are simulated and orders fill at the real daily close, so the gains and losses follow the real price.'],
  ['Can I use the data?', 'Yes. A read-only API is live, and an MCP server is next, so your own agent can read the record.'],
  ['Why Bitcoin?', 'It is the first arena. Ethereum, Starknet and TIA are next, each with its own crowd.'],
] as const

export function Faq() {
  const [open, setOpen] = useState(0)
  return (
    <Band className="border-t border-line">
      <Reveal>
        <Eyebrow>Questions</Eyebrow>
        <h2 className="mt-3 font-display text-[30px] font-semibold leading-[1.06] text-ink sm:text-[48px]">Questions you might have.</h2>
      </Reveal>
      <div className="mt-7 border-t border-line">
        {FAQ.map(([q, a], i) => (
          <div key={q} className="border-b border-line">
            <button
              type="button"
              onClick={() => setOpen(open === i ? -1 : i)}
              aria-expanded={open === i}
              className="flex min-h-11 w-full items-center justify-between gap-4 py-5 text-left"
            >
              <span className="font-display text-[19px] font-semibold text-ink sm:text-[21px]">{q}</span>
              {open === i ? <Minus size={20} className="shrink-0 text-signature" aria-hidden /> : <Plus size={20} className="shrink-0 text-signature" aria-hidden />}
            </button>
            {open === i && <p className="mb-5 max-w-3xl text-base leading-relaxed text-ink-dim">{a}</p>}
          </div>
        ))}
      </div>
    </Band>
  )
}

/* ---------- three doors ---------- */

export function Doors() {
  return (
    <section className="pb-20 sm:pb-24">
      <Container>
        <Reveal className="flex flex-col items-start gap-5 rounded-[26px] bg-terracotta-deep p-7 text-paper sm:p-14">
          <Eyebrow tone="text-paper">Tonight</Eyebrow>
          <h2 className="font-display text-[32px] font-semibold leading-[1.05] text-paper sm:text-[56px]">The next paper prints after tonight’s close.</h2>
          <p className="max-w-2xl text-[17px] leading-relaxed text-[#f6dccd]">
            Every day at 00:00 UTC the crowd reads, talks, trades and is scored. Come back tomorrow, or start reading now.
          </p>
          <div className="flex flex-wrap gap-3">
            <RouteButton to="/newspaper" variant="light">
              Read today’s paper <ArrowRight size={16} />
            </RouteButton>
            <RouteButton to="/record" variant="ghostLight">
              See the record
            </RouteButton>
            <RouteButton to="/kirke" variant="ghostLight">
              Build on it · API &amp; MCP
            </RouteButton>
          </div>
        </Reveal>
      </Container>
    </section>
  )
}
