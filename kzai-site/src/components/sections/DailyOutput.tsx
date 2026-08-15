import type { ReactNode } from 'react'
import { SITE } from '../../data/site'
import { Section } from '../layout/Section'
import { Badge } from '../ui/Badge'
import { Reveal } from '../ui/Reveal'

const SCENARIOS = [
  {
    label: 'Grind higher toward $64k',
    probability: 0.48,
    tone: 'text-bullish',
  },
  {
    label: 'Fakeout above $63k, reverse',
    probability: 0.34,
    tone: 'text-warn',
  },
  {
    label: 'Breakdown below $58.2k',
    probability: 0.18,
    tone: 'text-bearish',
  },
] as const

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 border-t border-line/60 py-3 first:border-t-0">
      <span className="num text-xs uppercase tracking-wider text-ink-faint">
        {label}
      </span>
      {children}
    </div>
  )
}

export function DailyOutput() {
  return (
    <Section
      id="every-day"
      eyebrow="Every day"
      title="One verdict card a day. Auditable forever."
      lede="This is what a daily SimulationResult looks like: scenarios with probabilities instead of one absolute call, and always the condition that would prove the whole read wrong. Since 2026-08-01 every verdict also pins its horizon — a short-term bias means the next one or two daily closes, a medium-term bias means one to two weeks — so a call can never quietly stretch its own deadline."
    >
      <Reveal>
        <div className="panel mx-auto max-w-2xl rounded-xl p-6 sm:p-8">
          <div className="flex items-center justify-between gap-3">
            <span className="num text-[10px] uppercase tracking-[0.2em] text-ink-faint">
              Simulation result · illustrative example
            </span>
            <Badge tone="bullish">bullish · 0.71</Badge>
          </div>

          <div className="mt-6">
            <Row label="herding (headcount)">
              <span className="num text-sm font-bold text-bullish">+0.67</span>
            </Row>
            <Row label="herding (capital)">
              <span className="num text-sm font-bold text-bearish">−0.20</span>
            </Row>
            <Row label="trap probability">
              <span className="num text-sm font-bold text-warn">0.34</span>
            </Row>
            <Row label="horizon">
              <span className="num text-sm font-bold text-ink">
                short-term · next 1–2 daily closes
              </span>
            </Row>
          </div>

          <div className="mt-6">
            <p className="num text-[10px] uppercase tracking-[0.2em] text-ink-faint">
              Scenarios, not certainties
            </p>
            <ul className="mt-3 space-y-2.5">
              {SCENARIOS.map((s) => (
                <li key={s.label} className="flex items-center gap-3">
                  <span className={`num w-10 shrink-0 text-sm font-bold ${s.tone}`}>
                    {(s.probability * 100).toFixed(0)}%
                  </span>
                  <span className="h-1.5 rounded-full bg-panel-2" style={{ width: `${s.probability * 55}%` }}>
                    <span className="sr-only">{(s.probability * 100).toFixed(0)}% probability</span>
                  </span>
                  <span className="text-sm text-ink-dim">{s.label}</span>
                </li>
              ))}
            </ul>
          </div>

          <p className="mt-6 rounded-md border border-line bg-panel-2 px-4 py-3 text-sm leading-relaxed text-ink">
            <span className="num mr-2 text-[10px] uppercase tracking-wider text-warn">
              invalidation
            </span>
            A daily close below $58.2k invalidates this read. Below that level,
            stop trusting it.
          </p>

          <p className="num mt-5 text-center text-[11px] text-ink-faint">
            logged to an append-only run log · scored against the next real
            close, denominator attached
          </p>
        </div>
      </Reveal>

      <p className="num mt-6 text-center text-xs uppercase tracking-wider text-warn/80">
        {SITE.disclaimer} All numbers above are illustrative.
      </p>
    </Section>
  )
}
