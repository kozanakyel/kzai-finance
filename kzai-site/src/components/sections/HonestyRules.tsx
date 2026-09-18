import { ArrowRight, FileText } from 'lucide-react'
import { PAPER } from '../../data/paper'
import { HONESTY_RULES } from '../../data/trackRecord'
import { Section } from '../layout/Section'
import { LinkButton, RouteButton } from '../ui/Button'
import { Reveal } from '../ui/Reveal'

export function HonestyRules() {
  return (
    <Section
      id="honesty"
      eyebrow="Honesty rules"
      title="We publish the score even while it's embarrassing"
      lede="The first version of this system was scored, found worse than doing nothing, and published as a paper. The crowd exists because of that failure — and it runs under the same rules that made the failure visible in 25 days instead of years."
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
          <LinkButton href={PAPER.pdfUrl} target="_blank" rel="noopener noreferrer" variant="ghost">
            <FileText size={15} />
            Read the v1 post-mortem
          </LinkButton>
        </div>
      </Reveal>
    </Section>
  )
}
