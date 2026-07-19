import { ArrowRight } from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Section } from '../components/layout/Section'
import { Badge } from '../components/ui/Badge'
import { RouteButton } from '../components/ui/Button'
import { Reveal } from '../components/ui/Reveal'
import { ENGINEERING_RULES, TECH_LAYERS } from '../data/technology'

export function Technology() {
  return (
    <>
      <PageHeader
        eyebrow="Technology"
        title="How it is built"
        lede="Three layers with an enforced dependency direction, a multi-provider price abstraction, six-source news triangulation, and a simulation chain whose math layers never call an LLM. Every one of those phrases is unpacked below."
      />

      <Section
        eyebrow="Architecture"
        title="Three layers, one direction"
        lede="Research produces the daily report, simulation produces the verdict, and validation scores them both. Data only ever flows forward — the layer that grades the results can never be touched by the layers being graded."
      >
        <div className="grid gap-5 lg:grid-cols-3">
          {TECH_LAYERS.map((layer, i) => (
            <Reveal key={layer.id} delay={i * 0.08} className="h-full">
              <article className="panel relative h-full overflow-hidden rounded-xl p-6">
                <span
                  aria-hidden
                  className="num pointer-events-none absolute -right-2 -top-4 text-7xl font-bold text-ink/5"
                >
                  {i + 1}
                </span>
                <div className="flex items-center gap-3">
                  <span className="num text-xs uppercase tracking-[0.16em] text-accent">
                    {layer.phase}
                  </span>
                  <Badge tone="bullish">shipped</Badge>
                </div>
                <h3 className="mt-3 text-lg font-semibold text-ink">
                  {layer.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-ink-dim">
                  {layer.plain}
                </p>
                <ul className="mt-5 space-y-2 border-t border-line/60 pt-4">
                  {layer.points.map((point) => (
                    <li
                      key={point}
                      className="flex items-start gap-2.5 text-sm leading-relaxed text-ink-dim"
                    >
                      <span className="mt-1.5 inline-block size-1.5 shrink-0 rounded-full bg-accent" />
                      {point}
                    </li>
                  ))}
                </ul>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="Engineering rules"
        title="The constraints that keep it honest"
        lede="Each rule exists for the same reason: a system that grades itself in public cannot afford a single place where a result could be nudged."
      >
        <div className="grid gap-5 sm:grid-cols-2">
          {ENGINEERING_RULES.map((rule, i) => (
            <Reveal key={rule.id} delay={i * 0.06} className="h-full">
              <article
                className={`panel h-full rounded-xl p-6 ${
                  rule.featured ? 'border border-accent/40' : ''
                }`}
              >
                <h3 className="num text-sm font-bold uppercase tracking-wider text-ink">
                  {rule.term}
                </h3>
                <p className="mt-3 text-sm leading-relaxed text-ink-dim">
                  {rule.plain}
                </p>
              </article>
            </Reveal>
          ))}
        </div>

        <Reveal delay={0.2}>
          <div className="mt-12 flex flex-wrap items-center gap-3">
            <RouteButton to="/roadmap" variant="ghost">
              What ships next
              <ArrowRight size={15} />
            </RouteButton>
            <RouteButton to="/#track-record" variant="ghost">
              How it is scored
              <ArrowRight size={15} />
            </RouteButton>
          </div>
        </Reveal>
      </Section>
    </>
  )
}
