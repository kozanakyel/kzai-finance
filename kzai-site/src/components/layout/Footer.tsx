import { Link } from 'react-router-dom'
import { Archive, ExternalLink, FileText, Mail } from 'lucide-react'
import { NAV, SITE } from '../../data/site'
import { PAPERS } from '../../data/paper'
import { POPULATIONS } from '../../data/trackRecord'
import { useApi } from '../../hooks/useApi'
import type { Health } from '../../lib/api'
import { Container } from './Container'
import { Wordmark } from './Wordmark'

function StatusLine() {
  const health = useApi<Health>('/health')
  if (health.status === 'ok') {
    const h = health.data
    return (
      <p className="num mt-3 text-xs text-ink-faint">
        record: {h.n_days_stored} {h.n_days_stored === 1 ? 'day' : 'days'} · newest {h.newest_day ?? 'n/a'} · api{' '}
        {h.version ?? 'n/a'}
        {h.db_reachable ? '' : ' · database unreachable'}
      </p>
    )
  }
  if (health.status === 'error') {
    return <p className="num mt-3 text-xs text-warn">record status unavailable: {health.detail}</p>
  }
  return <p className="num mt-3 text-xs text-ink-faint">record: reading status…</p>
}

export function Footer() {
  return (
    <footer className="border-t border-line/60 bg-panel/40">
      <Container>
        <div className="flex flex-col gap-10 py-14 sm:flex-row sm:justify-between">
          <div className="max-w-sm">
            <Wordmark />
            <p className="mt-4 text-sm leading-relaxed text-ink-dim">
              {SITE.tagline}. Realism, not prediction: a research vehicle whose goal is to make a simulated
              crowd behave measurably like a real one — with the scoring published either way.
            </p>
            <a
              href={`mailto:${SITE.contactEmail}`}
              className="num mt-5 inline-flex items-center gap-2 text-sm text-signature transition-colors hover:text-signature-soft"
            >
              <Mail size={14} />
              {SITE.contactEmail}
            </a>
            <StatusLine />
          </div>

          <div className="flex flex-wrap gap-14">
            <nav className="flex flex-col gap-3">
              <p className="num text-xs uppercase tracking-[0.2em] text-ink-faint">Pages</p>
              {NAV.map((item) => (
                <Link key={item.to} to={item.to} className="text-sm text-ink-dim transition-colors hover:text-ink">
                  {item.label}
                </Link>
              ))}
            </nav>

            <nav className="flex max-w-xs flex-col gap-3">
              <p className="num text-xs uppercase tracking-[0.2em] text-ink-faint">Research</p>
              {PAPERS.map((paper) => (
                <a
                  key={paper.id}
                  href={paper.pdfUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-start gap-2 text-sm text-ink-dim transition-colors hover:text-ink"
                >
                  <FileText size={14} className="mt-0.5 shrink-0" />
                  {paper.shortTitle} (PDF)
                </a>
              ))}
              {POPULATIONS.map((p) => (
                <Link
                  key={p.id}
                  to={`/record?population=${p.id}`}
                  className="inline-flex items-start gap-2 text-sm text-ink-dim transition-colors hover:text-ink"
                >
                  <Archive size={14} className="mt-0.5 shrink-0" />
                  Record of {p.id}, {p.label}
                </Link>
              ))}
              <a
                href={SITE.apiDocsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-start gap-2 text-sm text-ink-dim transition-colors hover:text-ink"
              >
                <ExternalLink size={14} className="mt-0.5 shrink-0" />
                The read-only API (schema)
              </a>
            </nav>
          </div>
        </div>

        <div className="border-t border-line/60 py-6">
          <p className="num text-xs font-medium uppercase tracking-wider text-warn">{SITE.disclaimer}</p>
          <p className="mt-2 text-xs text-ink-faint">
            KZAI Finance publishes simulation research, scoring and post-mortems — never buy/sell signals,
            personalized advice or implied returns. The crowd trades on paper only.
          </p>
        </div>
      </Container>
    </footer>
  )
}
