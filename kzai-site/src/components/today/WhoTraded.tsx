import { Link } from 'react-router-dom'
import { archetypeHex, archetypeInk, archetypeLabel } from '../../data/personalities'
import { usePopulation } from '../../hooks/usePopulation'
import type { PersonDay } from '../../lib/api'
import { usd } from '../../lib/format'

const GROUPS: { source: PersonDay['order_source']; title: string }[] = [
  { source: 'decision', title: 'By judgement' },
  { source: 'reflex', title: 'By a rule set beforehand' },
  { source: 'schedule', title: 'On schedule' },
]

/** What fired a rule order, in words: the trigger as stored, made readable. */
const ruleName = (p: PersonDay) => {
  if (p.order_source === 'decision') return 'judgement'
  if (p.order_source === 'schedule') return p.trigger === 'dca' ? 'DCA' : 'schedule'
  return p.trigger.replace(/_loss$/, '').replace(/_/g, ' ')
}

const initials = (code: string) => {
  const [a, b] = code.split('-')
  return `${a.slice(0, 2)}${b ?? ''}`
}

/** The people who traded today, grouped by why, each with their own stored reason. */
export function WhoTraded({ people, date }: { people: PersonDay[]; date: string }) {
  const { href } = usePopulation()
  const traded = people.filter((p) => p.action !== 'HOLD')
  if (traded.length === 0) return <p className="text-[15px] text-ink-soft">Nobody traded today. Every order was a hold.</p>
  return (
    <div className="flex flex-col gap-6">
      {GROUPS.map((g) => {
        const rows = traded.filter((p) => p.order_source === g.source).sort((a, b) => Math.abs(b.order_usd) - Math.abs(a.order_usd))
        if (rows.length === 0) return null
        return (
          <div key={g.source} className="flex flex-col gap-2.5">
            <p className="num text-[11.5px] uppercase tracking-[0.06em] text-ink-faint">
              {g.title} · {rows.length}
            </p>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {rows.map((p) => (
                <article key={p.code} className="flex flex-col gap-2 rounded-none border border-hair p-4">
                  <div className="flex items-center gap-2.5">
                    <span
                      aria-hidden
                      className="num inline-flex size-9 shrink-0 items-center justify-center rounded-full text-[10.5px] font-semibold"
                      style={{ background: archetypeHex(p.archetype), color: archetypeInk(p.archetype) }}
                    >
                      {initials(p.code)}
                    </span>
                    <div className="min-w-0">
                      <Link
                        to={href('/today', { date, person: p.code })}
                        aria-label={`${p.code}, day by day`}
                        className="num inline-block py-1 text-[13.5px] font-semibold underline decoration-line underline-offset-4 hover:decoration-ink"
                      >
                        {p.code}
                      </Link>
                      <p className="text-[12.5px] text-ink-faint">{archetypeLabel(p.archetype)}</p>
                    </div>
                    <div className="ml-auto flex flex-col items-end gap-0.5 text-right">
                      <span className={`num rounded-md px-2 py-0.5 text-[10.5px] font-semibold text-paper ${p.action === 'SELL' ? 'bg-terracotta-deep' : 'bg-sea'}`}>
                        {p.action === 'SELL' ? 'SOLD' : 'BOUGHT'} · {ruleName(p)}
                      </span>
                      <span className="num text-[13px] font-semibold">{usd(Math.abs(p.order_usd))}</span>
                    </div>
                  </div>
                  {(p.read_note || p.journal) && <p className="text-sm leading-relaxed text-ink-soft">“{p.read_note || p.journal}”</p>}
                </article>
              ))}
            </div>
          </div>
        )
      })}
    </div>
  )
}
