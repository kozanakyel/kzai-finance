import { METRICS } from '../../data/metrics'
import type { MetricExplainer } from '../../data/metrics'
import { Section } from '../layout/Section'
import { Reveal } from '../ui/Reveal'

const TONE_TEXT: Record<MetricExplainer['tone'], string> = {
  bullish: 'text-bullish',
  bearish: 'text-bearish',
  accent: 'text-signature-soft',
  warn: 'text-warn',
  neutral: 'text-ink',
}

function MetricCard({ m }: { m: MetricExplainer }) {
  return (
    <article className="panel flex h-full flex-col rounded-xl p-6">
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="num text-xs uppercase tracking-[0.16em] text-ink-faint">
          {m.label}
        </h3>
        <span className={`num text-xl font-bold ${TONE_TEXT[m.tone]}`}>
          {m.sample}
        </span>
      </div>
      <p className="mt-4 text-sm leading-relaxed text-ink-dim">{m.plain}</p>
      <p className="mt-3 flex-1 text-sm leading-relaxed text-ink">
        <span className="num mr-2 text-[10px] uppercase tracking-wider text-signature">
          why it matters
        </span>
        {m.why}
      </p>
    </article>
  )
}

export function Metrics() {
  const herding = METRICS.filter((m) => m.id.startsWith('herding-'))
  const rest = METRICS.filter((m) => !m.id.startsWith('herding-'))

  return (
    <Section
      id="metrics"
      eyebrow="Reading the output"
      title="What 0.62 actually means"
      lede="Every number on the verdict card above, decoded. No metric ships without a plain-language definition — if you cannot explain a number, you cannot risk money on it."
    >
      <div className="grid gap-5 sm:grid-cols-2">
        {/* The two herding gauges share one wide card: the divergence between
            them is the concept, so they are explained side by side. */}
        <Reveal className="sm:col-span-2">
          <article className="panel rounded-xl p-6">
            <div className="grid gap-6 sm:grid-cols-2">
              {herding.map((m) => (
                <div key={m.id}>
                  <div className="flex items-baseline justify-between gap-3">
                    <h3 className="num text-xs uppercase tracking-[0.16em] text-ink-faint">
                      {m.label}
                    </h3>
                    <span
                      className={`num text-xl font-bold ${TONE_TEXT[m.tone]}`}
                    >
                      {m.sample}
                    </span>
                  </div>
                  <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                    {m.plain}
                  </p>
                </div>
              ))}
            </div>
            <p className="mt-6 border-t border-line/60 pt-4 text-sm leading-relaxed text-ink">
              <span className="num mr-2 text-[10px] uppercase tracking-wider text-warn">
                the tell
              </span>
              When the crowd leans one way and the capital leans the other,
              somebody is being set up. That divergence is the raw material of a
              trap — and the single most important thing on the card.
            </p>
          </article>
        </Reveal>

        {rest.map((m, i) => (
          <Reveal key={m.id} delay={i * 0.06} className="h-full">
            <MetricCard m={m} />
          </Reveal>
        ))}
      </div>
    </Section>
  )
}
