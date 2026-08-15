import { Check } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { Reveal } from '../components/ui/Reveal'
import { MILESTONES } from '../data/roadmap'
import type { MilestoneStatus } from '../data/roadmap'
import { SITE } from '../data/site'

const STATUS_BADGE: Record<
  MilestoneStatus,
  { tone: 'bullish' | 'signature' | 'warn'; label: string }
> = {
  shipped: { tone: 'bullish', label: 'shipped' },
  reset: { tone: 'warn', label: 'the reset' },
  next: { tone: 'signature', label: 'up next' },
}

const DOT: Record<MilestoneStatus, string> = {
  shipped: 'bg-bullish',
  reset: 'bg-warn',
  next: 'bg-signature',
}

export function Roadmap() {
  return (
    <>
      <PageHeader
        eyebrow="Roadmap"
        title="What shipped, what failed, what's next"
        lede="The timeline pivots on 2026-08-15: the first observation window was scored, the result was negative, the components that carried no information were removed, and the record restarted from zero. The forward line is not a product plan — it is the audit's diagnosis, converted into five ordered development priorities."
      />

      <Section
        eyebrow="Timeline"
        title="Realism before anything else"
        lede="Each step below either has shipped, is the reset itself, or is one of the five priorities the post-mortem pointed to. Nothing on this page is a promise of returns — every step is scored the same way: against what the market actually did, on an append-only record, published either way."
      >
        <ol className="relative ml-2 border-l border-line/60 pl-8 sm:ml-4">
          {MILESTONES.map((m, i) => {
            const badge = STATUS_BADGE[m.status]
            return (
              <Reveal key={m.id} delay={i * 0.05}>
                <li className="relative pb-10 last:pb-0">
                  <span
                    aria-hidden
                    className={`absolute -left-[38.5px] top-1.5 size-2.5 rounded-full ${DOT[m.status]} ${
                      m.status === 'reset' ? 'ring-4 ring-warn/20' : ''
                    }`}
                  />
                  <div
                    className={`panel rounded-xl p-6 ${
                      m.status === 'reset' ? 'border border-warn/30' : ''
                    }`}
                  >
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="num text-xs uppercase tracking-[0.16em] text-signature">
                        {m.label}
                      </span>
                      <Badge tone={badge.tone}>{badge.label}</Badge>
                    </div>
                    <h3 className="mt-2 text-lg font-semibold text-ink">
                      {m.title}
                    </h3>
                    <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-dim">
                      {m.body}
                    </p>

                    {m.outcome && (
                      <p className="mt-4 flex max-w-2xl items-start gap-2.5 rounded-md border border-line bg-panel-2 px-4 py-3 text-sm leading-relaxed text-ink">
                        <Check
                          size={15}
                          className="mt-0.5 shrink-0 text-signature"
                          aria-hidden
                        />
                        {m.outcome}
                      </p>
                    )}
                  </div>
                </li>
              </Reveal>
            )
          })}
        </ol>

        <Reveal delay={0.2}>
          <p className="num mt-12 text-xs uppercase tracking-wider text-warn/80">
            {SITE.disclaimer}
          </p>
        </Reveal>
      </Section>
    </>
  )
}
