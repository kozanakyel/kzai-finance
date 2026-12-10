import type { ReactNode } from 'react'
import { Container } from './Container'
import { Reveal } from '../ui/Reveal'

type SectionProps = {
  id?: string
  eyebrow?: string
  title?: ReactNode
  lede?: ReactNode
  children: ReactNode
  className?: string
  /** A sea or black band with bone text instead of the bone page. */
  tone?: 'bone' | 'sea' | 'ink'
  /** Kept for callers that ask for the room; every section is full width now. */
  wide?: boolean
}

const TONES = {
  bone: { section: '', eyebrow: 'text-sea', title: 'text-ink', lede: 'text-ink-soft' },
  sea: { section: 'bg-black text-paper', eyebrow: 'text-sea-light', title: 'text-paper', lede: 'text-paper-dim' },
  ink: { section: 'bg-ink text-paper', eyebrow: 'text-sea-light', title: 'text-paper', lede: 'text-paper-dim' },
} as const

export function Section({ id, eyebrow, title, lede, children, className = '', tone = 'bone' }: SectionProps) {
  const t = TONES[tone]
  return (
    <section id={id} className={`scroll-mt-24 py-16 sm:py-24 ${t.section} ${className}`}>
      <Container>
        {(eyebrow || title || lede) && (
          <Reveal>
            <header className="mb-10 max-w-4xl sm:mb-12">
              {eyebrow && <p className={`eyebrow mb-4 ${t.eyebrow}`}>{eyebrow}</p>}
              {title && (
                <h2 className={`text-[34px] leading-[1.06] sm:text-5xl lg:text-[56px] ${t.title}`}>{title}</h2>
              )}
              {lede && <p className={`mt-5 max-w-3xl text-lg leading-relaxed ${t.lede}`}>{lede}</p>}
            </header>
          </Reveal>
        )}
        {children}
      </Container>
    </section>
  )
}
