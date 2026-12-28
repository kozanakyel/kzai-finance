import { ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { archetypeHex, archetypeInk, archetypeLabel } from '../../data/personalities'
import type { CrowdDay } from '../../lib/api'
import { decisionTrail, type DecisionTrail as Trail, type Step } from '../../lib/decisionTrail'

const longDate = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })

const initials = (code: string) => {
  const [kind, n] = code.split('-')
  return `${kind.slice(0, 2)}${n ?? ''}`
}

const STEP_BUTTON = 'inline-flex size-11 shrink-0 items-center justify-center border border-hair text-ink transition-colors hover:border-ink disabled:opacity-40'

/** The day before, a list of every stored day, the day after. */
export function DayStepper({ dates, selected, onChange }: { dates: string[]; selected: string; onChange: (day: string) => void }) {
  const i = dates.indexOf(selected)
  const prev = i > 0 ? dates[i - 1] : null
  const next = i >= 0 && i < dates.length - 1 ? dates[i + 1] : null
  return (
    <div className="flex max-w-xl items-center gap-2">
      <button type="button" className={STEP_BUTTON} aria-label="Previous day" disabled={!prev} onClick={() => prev && onChange(prev)}>
        <ChevronLeft size={18} aria-hidden />
      </button>
      <select
        aria-label="Day"
        value={selected}
        onChange={(e) => onChange(e.target.value)}
        className="h-11 min-w-0 flex-1 border border-hair bg-bg px-3 text-center text-base font-semibold text-ink [text-align-last:center]"
      >
        {i < 0 && <option value={selected}>{longDate(selected)}</option>}
        {[...dates].reverse().map((d) => (
          <option key={d} value={d}>{longDate(d)}</option>
        ))}
      </select>
      <button type="button" className={STEP_BUTTON} aria-label="Next day" disabled={!next} onClick={() => next && onChange(next)}>
        <ChevronRight size={18} aria-hidden />
      </button>
    </div>
  )
}

function SourceTag({ source }: { source: NonNullable<Trail['source']> }) {
  const look = source.kind === 'own' ? 'border-sea bg-sea text-paper' : 'border-dashed border-ink text-ink'
  return <span className={`num mt-2 inline-block border px-2 py-0.5 text-[12px] font-semibold ${look}`}>{source.label}</span>
}

function StepRow({ step, source, last = false, prose = false }: { step: Step; source?: Trail['source']; last?: boolean; prose?: boolean }) {
  return (
    <li className="relative pb-6 pl-8 last:pb-0">
      {!last && <span aria-hidden className="absolute -bottom-1 left-[6px] top-2 w-px bg-ink/30" />}
      <span aria-hidden className={`absolute left-0 top-[3px] size-[13px] border-[1.5px] border-ink ${step.known ? 'bg-ink' : 'bg-bg'}`} />
      <p className="text-[13px] text-ink-faint">{step.label}</p>
      <p className={`mt-0.5 ${prose && step.known ? 'text-[15px] leading-snug' : 'font-display text-[23px] font-light leading-tight'} ${step.known ? 'text-ink' : 'text-ink-soft'}`}>
        {step.word}
      </p>
      {step.note && <p className="mt-1 text-[13px] leading-snug text-ink-soft">{step.note}</p>}
      {source && <SourceTag source={source} />}
    </li>
  )
}

/** Who is being followed: the name is a list of everyone in the crowd that day, on the same day. */
export function PersonHeader({ code, people, archetype, coin, backTo, onChange }: {
  code: string
  /** Everyone with a row that day; empty while the day loads. */
  people: { code: string; archetype: string }[]
  archetype: string | null
  coin: string
  backTo: string
  onChange: (code: string) => void
}) {
  const kinds = [...new Set(people.map((p) => p.archetype))]
  // Opened from far down the day page: start this view at its top.
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [])
  return (
    <header>
      <Link to={backTo} className="num inline-flex min-h-11 items-center gap-1 text-[13px] text-sea hover:underline">
        <ChevronLeft size={14} aria-hidden /> The whole crowd
      </Link>
      <div className="mt-2 flex items-center gap-3">
        {archetype && (
          <span
            aria-hidden
            className="num inline-flex size-11 shrink-0 items-center justify-center rounded-full text-[12px] font-semibold"
            style={{ background: archetypeHex(archetype), color: archetypeInk(archetype) }}
          >
            {initials(code)}
          </span>
        )}
        <div>
          <h1 className="sr-only">{code}</h1>
          <span className="relative -my-1 flex items-center">
            <select
              aria-label="Person"
              value={code}
              onChange={(e) => onChange(e.target.value)}
              className="h-11 cursor-pointer appearance-none [field-sizing:content] bg-bg pr-8 font-display text-[30px] font-light leading-none text-ink"
            >
              {!people.some((p) => p.code === code) && <option value={code}>{code}</option>}
              {kinds.map((kind) => (
                <optgroup key={kind} label={archetypeLabel(kind)}>
                  {people.filter((p) => p.archetype === kind).map((p) => (
                    <option key={p.code} value={p.code}>{p.code}</option>
                  ))}
                </optgroup>
              ))}
            </select>
            <ChevronDown size={20} aria-hidden className="pointer-events-none absolute right-0" />
          </span>
          <p className="mt-1 text-[14px] text-ink-soft">{archetype ? `${archetypeLabel(archetype)} · ${coin}` : coin}</p>
        </div>
      </div>
    </header>
  )
}

/** One person's stored day: what they saw, expected, wanted, and what happened, kept apart. */
export function DecisionTrail({ day, code, date }: { day: CrowdDay; code: string; date: string }) {
  const person = day.people.find((p) => p.code === code)
  if (!person) return <p className="text-[15px] text-ink-soft">The record has no row for {code} on this day.</p>
  const trail = decisionTrail(person, date, !!day.flow_split)
  return (
    <section aria-label={`${code} on ${longDate(date)}`} className="max-w-xl">
      <h2 className="mb-6 text-[30px] leading-[1.1] text-ink">{trail.headline}</h2>
      <ol>
        <StepRow step={trail.saw} prose />
        <StepRow step={trail.expected} />
        <StepRow step={trail.wanted} />
        <StepRow step={trail.happened} source={trail.source} last />
      </ol>
    </section>
  )
}
