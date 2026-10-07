import { ArrowRight, FileText } from 'lucide-react'
import { HONESTY_RULES } from '../../data/trackRecord'
import { Section } from '../layout/Section'
import { RouteButton } from '../ui/Button'
import { Reveal } from '../ui/Reveal'

export function HonestyRules() {
  return (
    <Section
      id="honesty"
      eyebrow="Honesty rules"
      title="We publish the score even while it's embarrassing"
      lede="The first two versions of this system were scored, lost to doing nothing, and were published as papers. The crowd exists because of those failures — and it runs under the same rules that made each of them visible in weeks instead of years."
    >
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {HONESTY_RULES.map((rule, i) => (
          <Reveal key={rule.id} delay={i * 0.05} className="h-full">
            <article className="panel h-full p-6">
              <h3 className="num text-sm font-bold uppercase tracking-wider text-ink">{rule.term}</h3>
              <p className="mt-3 text-sm leading-relaxed text-ink-dim">{rule.plain}</p>
            </article>
          </Reveal>
        ))}
      </div>

      <Reveal delay={0.2}>
        <div className="mt-12 flex flex-wrap items-center gap-3">
          <RouteButton to="/history" variant="ghost">
            Why the crowd exists
            <ArrowRight size={15} />
          </RouteButton>
          <RouteButton to="/history#papers" variant="ghost">
            <FileText size={15} />
            Read the post-mortems
          </RouteButton>
        </div>
      </Reveal>
    </Section>
  )
}
