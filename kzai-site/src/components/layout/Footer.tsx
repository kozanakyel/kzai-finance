import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { SITE } from '../../data/site'
import { publications, REPOSITORY } from '../../data/publications'
import { POPULATIONS } from '../../data/trackRecord'
import { Container } from './Container'
import { Wordmark } from './Wordmark'

const link = 'text-[15px] text-paper transition-colors hover:text-sea-light'

function Column({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-2.5">
      <p className="font-sans text-xs font-medium uppercase tracking-[0.14em] [font-stretch:75%] text-sea-light">{title}</p>
      {children}
    </div>
  )
}

export function Footer() {
  return (
    <footer className="bg-black text-paper">
      <Container>
        <div className="flex flex-col gap-12 py-14 lg:flex-row lg:justify-between">
          <div className="flex max-w-sm flex-col gap-5">
            <Wordmark onDark />
            <p className="font-display text-3xl font-light leading-tight">{SITE.slogan}</p>
            <p className="text-[15px] leading-relaxed text-paper-dim">{SITE.question}</p>
          </div>

          <nav aria-label="Footer" className="grid grid-cols-2 gap-10 sm:grid-cols-4 lg:gap-14">
            <Column title="Pages">
              <Link to="/how-it-works" className={link}>How it works</Link>
              <Link to="/today" className={link}>Today</Link>
              <Link to="/newspaper" className={link}>Newspaper</Link>
              <Link to="/record" className={link}>Record</Link>
              <Link to="/population" className={link}>Population</Link>
              <Link to="/research" className={link}>Research</Link>
            </Column>
            <Column title="Voyages">
              {[...POPULATIONS].reverse().map((p) => (
                <Link key={p.id} to={p.live ? '/record' : `/record?population=${p.id}`} className={link}>
                  {p.label} · {p.live ? 'live' : 'archived'}
                </Link>
              ))}
            </Column>
            <Column title="Builders">
              <Link to="/kirke#ways" className={link}>MCP server</Link>
              <a href="/skills/kzai/SKILL.md" download="SKILL.md" className={link}>Agent skill</a>
              <a href={REPOSITORY} className={link}>GitHub ↗</a>
              {publications.map((p) => (
                <a key={p.id} href={p.pdfUrl} target="_blank" rel="noopener noreferrer" className={link}>
                  {p.label} (PDF)
                </a>
              ))}
            </Column>
            <Column title="Family">
              <a href={SITE.kirkeUrl} target="_blank" rel="noopener noreferrer" className={link}>Kirke · kirkeai.org</a>
              <Link to="/kirke#fit" className={link}>Tiresias</Link>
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
