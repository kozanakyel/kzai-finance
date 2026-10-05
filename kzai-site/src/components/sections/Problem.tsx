import { ArrowRight, EyeOff, Fish, HelpCircle } from 'lucide-react'
import { Section } from '../layout/Section'
import { Reveal } from '../ui/Reveal'

const PAINS = [
  {
    icon: EyeOff,
    title: 'Black-box signals',
    pain: 'Every signal service claims an accuracy number. Almost none lets you audit it — the misses vanish, the denominator is a secret.',
    answer:
      'A public, append-only record with every miss and every denominator — and the failed first version published as a paper.',
  },
  {
    icon: Fish,
    title: 'Being exit liquidity',
    pain: 'By the time retail piles into a breakout, someone larger is often selling into it. The crowd provides the liquidity for its own trap.',
    answer:
      'A crowd whose positioning and forced-flow matrix show where the trap is: who would be forced to act at ±3% and ±5%, and for how much.',
  },
  {
    icon: HelpCircle,
    title: 'Direction without reasoning',
    pain: 'An arrow with no argument. "Bullish" tells you nothing about who is buying, why, what they read, or with how much money.',
    answer:
      'A ledger you can audit person by person, order by order — every wallet, every journal, every message they sent, one day at a time.',
  },
] as const

export function Problem() {
  return (
    <Section
      id="problem"
      eyebrow="The problem"
      title={
        <>
          Every signal service tells you <em className="not-italic text-signature-soft">what</em>.
          Almost none can show you <em className="not-italic text-signature-soft">who</em>.
        </>
      }
      lede="Retail traders are asked to trust unverifiable accuracy claims, trade against players they cannot see, and act on verdicts with no reasoning attached. KZAI was built against all three."
    >
      <div className="grid gap-5 sm:grid-cols-3">
        {PAINS.map((p, i) => (
          <Reveal key={p.title} delay={i * 0.08} className="h-full">
            <article className="panel flex h-full flex-col p-6">
              <p.icon size={20} className="text-ink-faint" aria-hidden />
              <h3 className="mt-4 text-lg font-semibold text-ink">{p.title}</h3>
              <p className="mt-2 flex-1 text-sm leading-relaxed text-ink-dim">{p.pain}</p>
              <p className="mt-5 flex items-start gap-2 border-t border-line/60 pt-4 text-sm leading-relaxed text-ink">
                <ArrowRight size={15} className="mt-0.5 shrink-0 text-signature" aria-hidden />
                <span>{p.answer}</span>
              </p>
            </article>
          </Reveal>
        ))}
      </div>
    </Section>
  )
}
