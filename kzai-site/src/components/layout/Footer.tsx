import { Link } from 'react-router-dom'
import { Mail } from 'lucide-react'
import { NAV, SITE } from '../../data/site'
import { Container } from './Container'
import { Wordmark } from './Wordmark'

export function Footer() {
  return (
    <footer className="border-t border-line/60 bg-panel/40">
      <Container>
        <div className="flex flex-col gap-10 py-14 sm:flex-row sm:justify-between">
          <div className="max-w-sm">
            <Wordmark />
            <p className="mt-4 text-sm leading-relaxed text-ink-dim">
              {SITE.tagline}. Six behavioral archetypes, game theory and
              market-maker incentives, scored in public against honest
              baselines.
            </p>
            <a
              href={`mailto:${SITE.contactEmail}`}
              className="num mt-5 inline-flex items-center gap-2 text-sm text-signature transition-colors hover:text-signature-soft"
            >
              <Mail size={14} />
              {SITE.contactEmail}
            </a>
          </div>

          <nav className="flex flex-col gap-3">
            <p className="num text-xs uppercase tracking-[0.2em] text-ink-faint">
              Pages
            </p>
            {NAV.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className="text-sm text-ink-dim transition-colors hover:text-ink"
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>

        <div className="border-t border-line/60 py-6">
          <p className="num text-xs font-medium uppercase tracking-wider text-warn">
            {SITE.disclaimer}
          </p>
          <p className="mt-2 text-xs text-ink-faint">
            KZAI Finance sells simulation, research and reports — never buy/sell
            signals, personalized advice or guaranteed returns.
          </p>
        </div>
      </Container>
    </footer>
  )
}
