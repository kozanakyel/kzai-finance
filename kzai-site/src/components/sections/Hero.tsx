import { ArrowDown, ArrowRight } from 'lucide-react'
import { Container } from '../layout/Container'
import { LinkButton, RouteButton } from '../ui/Button'
import { ErrorNote } from '../ui/DataState'
import { TrapBadge, VerdictBadge } from '../ui/VerdictBadge'
import { CrowdFlow, pickQuotes } from '../diagrams/CrowdFlow'
import { useApi } from '../../hooks/useApi'
import type { CrowdDay, CrowdLatest, CrowdRun, Message, People } from '../../lib/api'
import { MESSAGE_ROUND_LABEL, PIPELINE_NOTE, PIPELINE_TIME } from '../../lib/api'
import { numSigned, ratioPct, ratioPctSigned, usd, usdSigned } from '../../lib/format'
import { ARCHETYPES, TONE_HEX, archetypeHex } from '../../data/personalities'
import { SITE } from '../../data/site'

type Latest = ReturnType<typeof useApi<CrowdLatest>>

function Badge({ latest }: { latest: Latest }) {
  let tail = 'loading the record…'
  let dot = 'bg-ink-faint'
  if (latest.status === 'ok') {
    const { run, n_days_stored } = latest.data
    tail = `population ${run.population_id} · ${n_days_stored} ${n_days_stored === 1 ? 'day' : 'days'} stored · newest ${run.simulation_date}`
    dot = 'bg-bullish'
  } else if (latest.status === 'error') {
    tail = latest.httpStatus === 404 ? 'no day stored yet' : 'record unavailable'
    dot = 'bg-warn'
  }
  return (
    <p className="num mb-5 inline-flex items-center gap-2 rounded-full border border-line bg-panel px-3 py-1.5 text-[11px] uppercase tracking-[0.16em] text-ink-dim">
      <span className={`inline-block size-1.5 rounded-full ${dot}`} />
      live record · {tail}
    </p>
  )
}

function VerdictStrip({ latest }: { latest: Latest }) {
  if (latest.status === 'loading' || latest.status === 'idle') {
    return (
      <div className="panel animate-pulse px-5 py-4" aria-busy="true">
        <span className="sr-only">Loading the newest run…</span>
        <div className="h-3 w-2/3 bg-panel-2" />
      </div>
    )
  }
  if (latest.status === 'error') {
    return (
      <div className="space-y-3">
        <ErrorNote what="the newest run" detail={latest.detail} httpStatus={latest.httpStatus} />
        {latest.httpStatus === 404 && (
          <p className="text-sm leading-relaxed text-ink-dim">The record starts with the first stored day. {PIPELINE_NOTE}</p>
        )}
      </div>
    )
  }
  const { run, verdict_line } = latest.data
  return (
    <div className="panel px-5 py-4 sm:px-6">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
        <span className="num text-xs uppercase tracking-[0.16em] text-ink-faint">{run.simulation_date}</span>
        <VerdictBadge verdict={run.verdict} />
        <span className="num text-sm text-ink">
          heads <strong>{run.heads_buy}</strong> buy · <strong>{run.heads_sell}</strong> sell ·{' '}
          <strong>{run.heads_hold}</strong> hold
          {run.heads_asleep > 0 && (
            <>
              {' '}
              · <strong>{run.heads_asleep}</strong> asleep
            </>
          )}
        </span>
        <span className="num text-sm text-ink">
          net flow <strong>{ratioPctSigned(run.flow_ratio)}</strong> of equity
        </span>
        <TrapBadge side={run.trap_side} />
      </div>
      <p className="num mt-3 text-xs leading-relaxed text-ink-dim">{verdict_line}</p>
    </div>
  )
}

/** A centred diverging bar: zero in the middle, the value as a filled span. */
function Gauge({
  value,
  scale,
  ticks = [],
  color,
  soft = false,
}: {
  value: number
  scale: number
  ticks?: number[]
  color: string
  soft?: boolean
}) {
  const clamp = (v: number) => Math.max(-1, Math.min(1, scale > 0 ? v / scale : 0))
  const v = clamp(value)
  const left = v < 0 ? 50 + v * 50 : 50
  const width = Math.abs(v) * 50
  return (
    <div className="relative h-2 w-full bg-panel-2" aria-hidden>
      <div className="absolute inset-y-0" style={{ left: `${left}%`, width: `${width}%`, background: color, opacity: soft ? 0.55 : 1 }} />
      <div className="absolute -inset-y-1 w-px bg-ink" style={{ left: '50%' }} />
      {ticks.map((t) => (
        <div key={t} className="absolute -inset-y-0.5 w-px bg-ink-faint" style={{ left: `${50 + clamp(t) * 50}%` }} />
      ))}
    </div>
  )
}

function DayCard({ run }: { run?: CrowdRun }) {
  const sections = run?.payload.newspaper_sections_present
  const overall = run?.payload.sentiment?.overall
  return (
    <aside className="panel flex flex-col gap-3 p-5">
      <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">the day</p>
      {run ? (
        <>
          <p className="num text-sm font-bold text-ink">{run.simulation_date}</p>
          <p className="num text-[11px] leading-relaxed text-ink-faint">
            run at {PIPELINE_TIME} · for the day that closed
          </p>
          <div className="border-t border-line/60 pt-3">
            <p className="num text-[11px] text-ink-faint">the paper</p>
            <div className="mt-1.5 space-y-1.5" aria-hidden>
              {[86, 64, 78, 52].map((w, i) => (
                <div key={i} className="h-1 bg-line" style={{ width: `${w}%` }} />
              ))}
            </div>
            <p className="num mt-1.5 text-[11px] text-ink-dim">
              {sections ? `${sections.length} of 6 sections` : 'sections n/a'}
              {overall !== undefined && overall !== null ? ` · mood ${numSigned(overall, 2)}` : ''}
            </p>
          </div>
          <div className="border-t border-line/60 pt-3">
            <p className="num text-[11px] text-ink-faint">the close</p>
            <p className="num mt-1 text-sm font-bold text-ink">{usd(run.close)}</p>
            <p className="num mt-0.5 text-[11px] text-ink-faint">{run.symbol}</p>
          </div>
        </>
      ) : (
        <p className="num text-[11px] leading-relaxed text-ink-faint">{PIPELINE_NOTE}</p>
      )}
    </aside>
  )
}

function VerdictCard({ run, messages }: { run?: CrowdRun; messages: Message[] }) {
  if (!run) {
    return (
      <aside className="panel flex flex-col p-5">
        <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">crowd verdict</p>
        <p className="mt-4 text-2xl text-ink-faint">no stored day yet</p>
        <p className="num mt-2 text-[11px] text-ink-faint">numbers appear when the record has a day</p>
      </aside>
    )
  }
  const color = run.verdict === 'bullish' ? '#4a7c47' : run.verdict === 'bearish' ? '#a4462b' : '#57554c'
  const spoke = new Set(messages.map((m) => m.from)).size
  const awake = run.n_personas - run.heads_asleep
  return (
    <aside className="panel flex flex-col p-5">
      <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">crowd verdict · {run.simulation_date}</p>
      <p className="mt-2 text-4xl leading-none" style={{ color }}>
        {run.verdict}
      </p>
      <p className="num mt-2 text-[11px] text-ink-faint">
        net flow {ratioPctSigned(run.flow_ratio)} of equity · margin ±{ratioPct(run.verdict_margin, 0)}
      </p>

      <div className="mt-4 border-t border-line/60 pt-4">
        <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">what the money did</p>
        <div className="mt-2">
          <Gauge
            value={run.flow_ratio}
            scale={Math.max(Math.abs(run.flow_ratio), run.verdict_margin * 2.5)}
            ticks={[-run.verdict_margin, run.verdict_margin]}
            color={run.flow_ratio >= 0 ? '#4a7c47' : '#a4462b'}
          />
        </div>
        <p className="num mt-1.5 text-[11px] text-ink-dim">{usdSigned(run.net_flow_usd)} filled by the ledger</p>
      </div>

      <div className="mt-4 border-t border-line/60 pt-4">
        <div className="flex items-baseline justify-between gap-2">
          <p className="num text-[10px] uppercase tracking-[0.18em] text-ink-faint">what they said</p>
          <p className="text-[11px] italic text-signature">opinion, not money</p>
        </div>
        {run.belief_balance === null ? (
          <p className="num mt-2 text-[11px] text-ink-dim">no belief read for this population</p>
        ) : (
          <>
            <div className="mt-2">
              <Gauge value={run.belief_balance} scale={1} color={run.belief_balance >= 0 ? '#4a7c47' : '#a4462b'} soft />
            </div>
            <p className="num mt-1.5 text-[11px] text-ink-dim">
              belief balance {numSigned(run.belief_balance, 2)}
              {run.pent_up_buy_usd !== null || run.pent_up_sell_usd !== null
                ? ` · pent-up ${usd(run.pent_up_buy_usd)} buy / ${usd(run.pent_up_sell_usd)} sell`
                : ''}
            </p>
          </>
        )}
      </div>

      <dl className="num mt-4 space-y-1.5 border-t border-line/60 pt-4 text-[12px]">
        {run.heads_asleep > 0 && (
          <div className="flex justify-between gap-3">
            <dt className="text-ink-dim">awake · asleep</dt>
            <dd className="font-bold text-ink">
              {awake} · {run.heads_asleep}
            </dd>
          </div>
        )}
        {messages.length > 0 && (
          <div className="flex justify-between gap-3">
            <dt className="text-ink-dim">spoke today</dt>
            <dd className="font-bold text-ink">
              {spoke} of {run.n_personas}
            </dd>
          </div>
        )}
        <div className="flex justify-between gap-3">
          <dt className="text-ink-dim">bought · sold · held</dt>
          <dd className="font-bold text-ink">
            {run.heads_buy} · {run.heads_sell} · {run.heads_hold}
          </dd>
        </div>
        {run.n_reflex_orders > 0 && (
          <div className="flex justify-between gap-3">
            <dt className="text-ink-dim">of which reflexes</dt>
            <dd className="font-bold text-ink">{run.n_reflex_orders}</dd>
          </div>
        )}
      </dl>
    </aside>
  )
}

function Quotes({ quotes, archetypeOf }: { quotes: Message[]; archetypeOf: Map<string, string> }) {
  if (quotes.length === 0) return null
  return (
    <ul className="mt-4 grid gap-3 sm:grid-cols-3">
      {quotes.map((q) => {
        const arch = archetypeOf.get(q.from)
        const color = arch ? archetypeHex(arch) : '#8a887f'
        const text = q.text.length > 160 ? `${q.text.slice(0, 157).trimEnd()}…` : q.text
        return (
          <li key={`${q.from}-${q.round}-${q.kind}`} className="panel flex flex-col gap-2 p-4">
            <p className="num flex items-center gap-2 text-[10px] uppercase tracking-[0.16em] text-ink-faint">
              <span className="inline-block size-2 rounded-full" style={{ background: color }} aria-hidden />
              {q.from} · {MESSAGE_ROUND_LABEL[q.round].split(' · ')[0]} · {q.kind}
              {q.to && q.kind !== 'post' ? ` → ${q.to}` : ''}
            </p>
            <blockquote className="text-base leading-snug text-ink">“{text}”</blockquote>
            <p className="num text-[10px] uppercase tracking-wider text-ink-faint">simulated · in character</p>
          </li>
        )
      })}
    </ul>
  )
}

export function Hero() {
  const latest = useApi<CrowdLatest>('/crowd/latest')
  const people = useApi<People>('/crowd/people')
  const date = latest.status === 'ok' ? latest.data.run.simulation_date : null
  const day = useApi<CrowdDay>(date ? `/crowd/days/${date}` : null)

  const run = latest.status === 'ok' ? latest.data.run : undefined
  const rows = people.status === 'ok' ? people.data.people : undefined
  const dayData = day.status === 'ok' ? day.data : undefined
  const messages = dayData?.messages ?? []
  const quotes = pickQuotes(messages)
  const archetypeOf = new Map((rows ?? []).map((p) => [p.code, p.archetype]))

  return (
    <section className="relative overflow-hidden">
      <div className="grid-bg pointer-events-none absolute inset-0 opacity-[0.35]" />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_55%_at_50%_0%,rgba(194,118,79,0.09),transparent_70%)]" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-bg to-transparent" />

      <Container className="relative">
        <div className="py-20 sm:py-28">
          <Badge latest={latest} />

          <h1 className="max-w-4xl text-4xl font-semibold leading-[1.08] text-ink sm:text-5xl lg:text-6xl">
            {SITE.slogan}
          </h1>

          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-ink-dim sm:text-xl">{SITE.thesis}</p>

          <div className="mt-9 flex flex-wrap items-center gap-3">
            <RouteButton to="/today">
              See today’s crowd
              <ArrowRight size={15} />
            </RouteButton>
            <LinkButton href="#how-it-works" variant="ghost">
              How a day works
              <ArrowDown size={15} />
            </LinkButton>
          </div>

          <div className="mt-10 max-w-3xl">
            <VerdictStrip latest={latest} />
          </div>
        </div>

        <div className="pb-16 sm:pb-24">
          <div className="grid gap-4 lg:grid-cols-[180px_minmax(0,1fr)_270px]">
            <div className="order-3 lg:order-1">
              <DayCard run={run} />
            </div>
            <div className="panel order-1 min-w-0 p-3 sm:p-5 lg:order-2">
              <CrowdFlow run={run} people={rows} day={dayData} quoted={quotes.map((q) => q.from)} />
            </div>
            <div className="order-2 lg:order-3">
              <VerdictCard run={run} messages={messages} />
            </div>
          </div>

          <Quotes quotes={quotes} archetypeOf={archetypeOf} />

          {people.status === 'error' && (
            <ErrorNote what="the people" detail={people.detail} httpStatus={people.httpStatus} className="mt-4" />
          )}
          {day.status === 'error' && (
            <ErrorNote what="the day's words" detail={day.detail} httpStatus={day.httpStatus} className="mt-4" />
          )}
          {dayData && messages.length === 0 && (
            <p className="num mt-4 text-center text-xs text-ink-faint">no messages stored for {dayData.run.simulation_date} · this population did not talk</p>
          )}

          <div className="num mt-5 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-[11px] text-ink-dim">
            {ARCHETYPES.map((a) => (
              <span key={a.id} className="inline-flex items-center gap-1.5">
                <span className="inline-block size-2.5 rounded-full" style={{ background: TONE_HEX[a.tone] }} aria-hidden />
                {a.label.toLowerCase()}
              </span>
            ))}
          </div>
          <p className="num mx-auto mt-3 max-w-3xl text-center text-xs leading-relaxed text-ink-faint">
            One dot per person, sized by the money they hold. Lines are today’s posts, replies and group
            messages; a ring marks who bought or sold (dashed: a reflex they set themselves); faded dots
            slept through the day; A marks the early movers. The verdict is arithmetic over the orders the
            ledger filled. The belief gauge beside it is only what they said. Every figure comes from the
            stored run; with none stored, the square shows no numbers.
          </p>
        </div>
      </Container>
    </section>
  )
}

