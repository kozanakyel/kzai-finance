import { ArrowRight } from 'lucide-react'
import { PERSONALITIES, TONE_HEX } from '../../data/personalities'
import type { Personality } from '../../data/personalities'
import { Section } from '../layout/Section'
import { Badge } from '../ui/Badge'
import { RouteButton } from '../ui/Button'
import { Reveal } from '../ui/Reveal'

function StatBar({
  label,
  value,
  color,
}: {
  label: string
  value: number
  color: string
}) {
  return (
    <div>
      <div className="num flex items-baseline justify-between text-[11px]">
        <span className="text-ink-faint">{label}</span>
        <span className="font-bold text-ink">{(value * 100).toFixed(0)}%</span>
      </div>
      <div className="mt-1 h-1 rounded-full bg-panel-2">
        <div
          className="h-1 rounded-full"
          style={{ width: `${value * 100}%`, backgroundColor: color }}
        />
      </div>
    </div>
  )
}

function ArchetypeCard({ p, index }: { p: Personality; index: number }) {
  const color = TONE_HEX[p.tone]
  return (
    <Reveal delay={index * 0.06} className="h-full">
      <article
        className="panel flex h-full flex-col rounded-xl border-l-2 p-6"
        style={{ borderLeftColor: color }}
      >
        <div className="flex items-center justify-between gap-3">
          <h3 className="text-base font-semibold text-ink">{p.label}</h3>
          <Badge tone={p.tone}>risk · {p.riskLabel}</Badge>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-4">
          <StatBar label="of people" value={p.population} color={color} />
          <StatBar label="of capital" value={p.capital} color={color} />
        </div>

        <p className="mt-5 text-sm leading-relaxed text-ink-dim">{p.behavior}</p>

        <blockquote className="mt-4 border-l border-line pl-3 text-sm italic leading-relaxed text-ink">
          “{p.innerVoice}”
        </blockquote>

        <p className="mt-4 flex-1" />
        <p className="border-t border-line/60 pt-3 text-xs leading-relaxed text-ink-faint">
          {p.biases}
        </p>
      </article>
    </Reveal>
  )
}

export function Archetypes() {
  return (
    <Section
      id="archetypes"
      wide
      eyebrow="The six agents"
      title="25% of the crowd holds 10% of the money. 3% holds 35%."
      lede="Each agent encodes a documented behavioral-finance bias — the same ones acting on real traders. Their decisions are weighted by the capital they control, because markets move on money, not headcount. If one of these sounds like you, that is the point."
    >
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {PERSONALITIES.map((p, i) => (
          <ArchetypeCard key={p.id} p={p} index={i} />
        ))}
      </div>

      <Reveal delay={0.2}>
        <div className="mt-10 flex flex-wrap items-center gap-x-4 gap-y-3">
          <p className="text-sm leading-relaxed text-ink-dim">
            In the first observation window, two of these six minds turned out
            to be constants — the audit that found it is published in full.
          </p>
          <RouteButton to="/science" variant="ghost">
            Read the post-mortem
            <ArrowRight size={15} />
          </RouteButton>
        </div>
      </Reveal>
    </Section>
  )
}
