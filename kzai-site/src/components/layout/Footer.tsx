import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { SITE } from '../../data/site'
import { PAPERS } from '../../data/paper'
import { POPULATIONS } from '../../data/trackRecord'
import { useApi } from '../../hooks/useApi'
import type { Health } from '../../lib/api'
import { Container } from './Container'
import { Wordmark } from './Wordmark'

function StatusLine() {
  const health = useApi<Health>('/health')
  if (health.status === 'ok') {
    return <p className="num text-xs text-paper-dim">api online · {health.data.version ?? 'n/a'}</p>
  }
  if (health.status === 'error') {
    return <p className="num text-xs text-saffron">api unreachable: {health.detail}</p>
  }
  return <p className="num text-xs text-paper-dim">api: checking…</p>
}

const link = 'text-[15px] text-paper transition-colors hover:text-saffron'

function Column({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-2.5">
      <p className="num text-xs font-medium uppercase tracking-[0.08em] text-saffron">{title}</p>
      {children}
    </div>
  )
}

export function Footer() {
  return (
    <footer className="bg-ink text-paper">
      <div className="meander" aria-hidden />
      <Container>
        <div className="flex flex-col gap-12 py-14 lg:flex-row lg:justify-between">
          <div className="flex max-w-sm flex-col gap-5">
            <Wordmark onDark />
            <p className="font-display text-2xl">{SITE.slogan}</p>
            <StatusLine />
          </div>

          <nav aria-label="Footer" className="grid grid-cols-2 gap-10 sm:grid-cols-4 lg:gap-14">
            <Column title="Pages">
              <Link to="/how-it-works" className={link}>How it works</Link>
              <Link to="/today" className={link}>Today</Link>
              <Link to="/record" className={link}>Record</Link>
              <Link to="/population" className={link}>Population</Link>
              <Link to="/research" className={link}>Research</Link>
            </Column>
            <Column title="Voyages">
              <Link to="/record" className={link}>Current · live</Link>
              {POPULATIONS.map((p) => (
                <Link key={p.id} to={`/record?population=${p.id}`} className={link}>
                  {p.label} · archived
                </Link>
              ))}
            </Column>
            <Column title="Builders">
              <a href={SITE.apiDocsUrl} target="_blank" rel="noopener noreferrer" className={link}>API docs</a>
              <Link to="/kirke#mcp" className={link}>MCP server</Link>
              {PAPERS.map((p) => (
                <a key={p.id} href={p.pdfUrl} target="_blank" rel="noopener noreferrer" className={link}>
                  {p.shortTitle} (PDF)
                </a>
              ))}
            </Column>
            <Column title="Family">
              <a href={SITE.kirkeUrl} target="_blank" rel="noopener noreferrer" className={link}>Kirke · kirkeai.org</a>
              <Link to="/kirke#family" className={link}>Tiresias</Link>
              <a href={`mailto:${SITE.contactEmail}`} className={link}>Get in touch</a>
            </Column>
          </nav>
        </div>

        <div className="border-t border-paper/20 py-6">
          <p className="num text-xs text-paper-dim">{SITE.disclaimer}</p>
        </div>
      </Container>
    </footer>
  )
}
