import { Check, Lock } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { Reveal } from '../components/ui/Reveal'
import { MILESTONES } from '../data/roadmap'
import type { MilestoneStatus } from '../data/roadmap'
import { SITE } from '../data/site'

const STATUS_BADGE: Record<
  MilestoneStatus,
  { tone: 'bullish' | 'signature' | 'neutral'; label: string }
> = {
  shipped: { tone: 'bullish', label: 'shipped' },
  next: { tone: 'signature', label: 'in progress' },
  gated: { tone: 'neutral', label: 'gated' },
}

const DOT: Record<MilestoneStatus, string> = {
  shipped: 'bg-bullish',
  next: 'bg-signature',
  gated: 'bg-ink-faint',
}

export function Roadmap() {
  return (
    <>
      <PageHeader
        eyebrow="Roadmap"
        title="Six months, dated and gated"
        lede="What has shipped, what has not, and the trigger conditions for every product bet. Validation comes first — monetization follows proof, not the other way round."
      />

      <Section
        eyebrow="Timeline"
        title="Validation before monetization"
        lede="Each step below either has shipped, has a statistical success criterion, or sits behind an explicit gate. Nothing on this page is a promise of returns — it is a build order."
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
                      m.status === 'next' ? 'ring-4 ring-signature/20' : ''
                    }`}
                  />
                  <div className="panel rounded-xl p-6">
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

                    {m.criterion && (
                      <p className="mt-4 flex max-w-2xl items-start gap-2.5 rounded-md border border-line bg-panel-2 px-4 py-3 text-sm leading-relaxed text-ink">
                        <Check
                          size={15}
                          className="mt-0.5 shrink-0 text-signature"
                          aria-hidden
                        />
                        {m.criterion}
                      </p>
                    )}

                    {m.gate && (
                      <div className="mt-4 max-w-2xl rounded-md border border-line bg-panel-2 px-4 py-3">
                        <p className="num flex items-center gap-2 text-[10px] uppercase tracking-wider text-ink-faint">
                          <Lock size={11} aria-hidden />
                          does not start until
                        </p>
                        <ul className="num mt-2 space-y-1 text-sm text-ink">
                          {m.gate.map((g) => (
                            <li key={g}>{g}</li>
                          ))}
                        </ul>
                      </div>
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
