import { ArrowRight } from 'lucide-react'
import { Section } from '../layout/Section'
import { RouteButton } from '../ui/Button'
import { ErrorNote, Loading } from '../ui/DataState'
import { Reveal } from '../ui/Reveal'
import { pickQuotes } from '../diagrams/CrowdFlow'
import { archetypeHex, archetypeInk, archetypeLabel } from '../../data/personalities'
import { SITE } from '../../data/site'
import type { ApiState } from '../../hooks/useApi'
import type { CrowdDay, Message, PersonDay } from '../../lib/api'
import { PIPELINE_TIME } from '../../lib/api'
import { titleCase, usd } from '../../lib/format'

function did(p: PersonDay | undefined): string {
  if (!p) return 'n/a'
  if (p.asleep) return 'asleep'
  const verb = p.action === 'BUY' ? 'bought' : p.action === 'SELL' ? 'sold' : 'held'
  const size = p.action !== 'HOLD' && p.order_usd > 0 ? ` ${usd(p.order_usd)}` : ''
  const why = p.order_source === 'reflex' || p.order_source === 'schedule' ? ' · a reflex they set' : ''
  return `${verb}${size}${why}`
}

function ChoiceCard({ q, person }: { q: Message; person?: PersonDay }) {
  const arch = person?.archetype ?? ''
  const text = q.text.length > 200 ? `${q.text.slice(0, 197).trimEnd()}…` : q.text
  return (
    <article className="flex h-full flex-col gap-3.5 rounded-[18px] bg-panel p-6 text-ink">
      <div className="flex items-center gap-3">
        <span
          aria-hidden
          className="inline-flex size-11 shrink-0 items-center justify-center rounded-full font-display text-[15px]"
          style={{ background: archetypeHex(arch), color: archetypeInk(arch) }}
        >
          {q.from.slice(0, 2)}
        </span>
        <div>
          <p className="num text-[15px] font-semibold">{q.from}</p>
          <p className="num text-xs text-ink-dim">
            {archetypeLabel(arch)}
            {person?.subtype ? ` · ${titleCase(person.subtype)}` : ''}
          </p>
        </div>
      </div>
      <div>
        <p className="num text-[11px] font-medium uppercase tracking-[0.08em] text-terracotta-deep">Said</p>
        <blockquote className="mt-1 text-[15px] leading-relaxed">“{text}”</blockquote>
      </div>
      <div className="mt-auto">
        <p className="num text-[11px] font-medium uppercase tracking-[0.08em] text-terracotta-deep">Did</p>
        <p className="mt-1.5 inline-block rounded-full border-[1.5px] border-ink px-3 py-1 text-sm font-medium">{did(person)}</p>
      </div>
      <p className="num text-[11px] text-ink-dim">simulated · in character · round {q.round}</p>
    </article>
  )
}

/** One bar split three ways, with its counts printed as x of n beneath it. */
function Split({ label, parts }: { label: string; parts: { name: string; n: number; fill: string }[] }) {
  const total = parts.reduce((s, p) => s + p.n, 0)
  return (
    <div className="flex flex-col gap-2">
      <p className="text-sm">{label}</p>
      <div className="flex h-[18px] overflow-hidden rounded-full border-[1.5px] border-paper" aria-hidden>
        {parts.map((p) => (
          <span key={p.name} style={{ flex: `${p.n} 1 0`, background: p.fill }} />
        ))}
      </div>
      <p className="num text-xs text-paper-dim">{parts.map((p) => `${p.name} ${p.n} of ${total}`).join(' · ')}</p>
    </div>
  )
}

export function TodayBand({ day }: { day: ApiState<CrowdDay> }) {
  return (
    <Section
      tone="sea"
      eyebrow={day.status === 'ok' ? `Today’s run · ${day.data.run.simulation_date} · ${PIPELINE_TIME}` : 'Today’s run'}
      title="What they did today."
      lede="Words and money are shown side by side, never merged into one call. The run is published after the day it describes has closed."
    >
      {day.status === 'error' && <ErrorNote what="today's run" detail={day.detail} httpStatus={day.httpStatus} />}
      {(day.status === 'loading' || day.status === 'idle') && <Loading lines={4} />}
      {day.status === 'ok' && <TodayBody day={day.data} />}
    </Section>
  )
}

function TodayBody({ day }: { day: CrowdDay }) {
  const rows = new Map(day.people.map((p) => [p.code, p]))
  const quotes = pickQuotes(day.messages)
  const awake = day.people.filter((p) => !p.asleep)
  const said = [
    { name: 'expects up', n: awake.filter((p) => p.read === 'bullish').length, fill: '#f2e9d8' },
    { name: 'expects down', n: awake.filter((p) => p.read === 'bearish').length, fill: '#e8a93b' },
    { name: 'unclear', n: awake.filter((p) => p.read !== 'bullish' && p.read !== 'bearish').length, fill: 'transparent' },
  ]
  const { run } = day
  const done = [
    { name: 'bought', n: run.heads_buy, fill: '#f2e9d8' },
    { name: 'sold', n: run.heads_sell, fill: '#e8a93b' },
    { name: 'held', n: run.heads_hold, fill: 'transparent' },
  ]
  const note = day.has_note ? (day.narrative.crowd_read ?? day.narrative.what_changed)?.trim() : undefined

  return (
    <div className="flex flex-col gap-8">
      {quotes.length > 0 ? (
        <div className="grid gap-5 md:grid-cols-3">
          {quotes.map((q, i) => (
            <Reveal key={`${q.from}-${q.round}`} delay={i * 0.06} className="h-full">
              <ChoiceCard q={q} person={rows.get(q.from)} />
            </Reveal>
          ))}
        </div>
      ) : (
        <p className="text-paper-dim">No words stored for {run.simulation_date}: this population did not talk.</p>
      )}

      <div className="flex flex-wrap gap-8">
        <div className="flex flex-[1_1_520px] flex-col gap-5 rounded-[18px] border border-paper/40 p-6">
          <p className="num text-xs font-medium uppercase tracking-[0.08em] text-saffron">Said vs did · same people, same day</p>
          <Split label="What they said they expect (awake people)" parts={said} />
          <Split label="What they did with their wallets" parts={done} />
        </div>
        <figure className="flex flex-[1_1_420px] flex-col justify-center gap-4">
          <p className="num text-xs font-medium uppercase tracking-[0.08em] text-saffron">Analyst note · explains, never votes</p>
          {note ? (
            <blockquote className="font-display text-2xl leading-snug sm:text-[28px]">“{note}”</blockquote>
          ) : (
            <p className="text-paper-dim">No analyst note for this day.</p>
          )}
          <p className="num text-xs text-paper-dim">{day.narrative.disclaimer || SITE.noteDisclaimer}</p>
          <div className="flex flex-wrap gap-3 pt-2">
            <RouteButton to="/today" variant="saffron">
              Open today’s paper
              <ArrowRight size={16} />
            </RouteButton>
            <RouteButton to="/record" variant="ghostLight">
              See the record
            </RouteButton>
          </div>
        </figure>
      </div>
    </div>
  )
}
